"""Yerel kamera kontrolü ve zaman tabanlı ilk jest profili."""
import math
import logging
import time
from .kontrol_durumu import ClassicControl, InputGuard
from .el_takibi import PROFILE_RATIO, Vision, palm_center, span
from .hareket_profili import MotionProfile
from ..tanilama import Performance
from queue import Queue, Empty
from .kamera_jestleri import ClickGesture, ExtraGestures, SelectionButton, WindowPinch, GesturePriority, TwoFingerPose
from .kamera_imlec import SmoothCursor
from .kamera_akis import LatestCamera
from .kamera_performans import CameraPerformance
import threading
from .control_modes import SinglePinch
from .window_geometry import desktop_point, drag_window
from ..gesture_editor import load as load_gestures, RuleEngine, execute as execute_gesture
from .kamera_goz import GazeEngine, GazeOverlay, GazeCalibration, gaze_available
from .kamera_kalibrasyon import load_profiles, save_profiles, restore_profiles, AutoCalibration
from .kamera_kalibrasyon import PROFILE, StableHand, load_profile_sources
from .jest_analizi import GestureHistory, JOINTS, SessionFit, depth_features
from ..season import Season
from ..theme import tone, bgr
from PySide6.QtCore import QThread, Signal, Qt, QTimer, QRect, QRectF
from ..app_storage import Settings as QSettings
from PySide6.QtGui import QImage, QPainterPath, QPen
from ..surfaces import draw_standby
from ..i18n_widgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox, QSpinBox, QComboBox, QDialog, QTabWidget, QGridLayout
from ..i18n_widgets import QPainter
from ..i18n import tr


def fit_frame(image, width, height):
    import cv2
    h,w = image.shape[:2]
    ratio = min(width/w, height/h, 1.)
    if ratio == 1.:
        return image
    return cv2.resize(image,(max(1,round(w*ratio)),max(1,round(h*ratio))))


def rgb_frame(rgb):
    return QImage(rgb.data,rgb.shape[1],rgb.shape[0],rgb.strides[0],QImage.Format.Format_RGB888).copy()


def draw_hand_skeleton(image, hands):
    import cv2
    connections=((0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),
                 (5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),
                 (13,17),(0,17),(17,18),(18,19),(19,20))
    height,width=image.shape[:2]
    line_color,node_color=bgr(65),bgr(89)
    for points in hands:
        pixels=[(int(p.x*width),int(p.y*height)) for p in points]
        for a,b in connections:
            cv2.line(image,pixels[a],pixels[b],line_color,1,cv2.LINE_AA)
        for point in pixels:
            cv2.circle(image,point,3,node_color,-1,cv2.LINE_AA)


def joint_angle(a, b, c, aspect):
    """Ekran en-boy oranını hesaba katan eklem açısı."""
    u = ((a.x-b.x)*aspect, a.y-b.y)
    v = ((c.x-b.x)*aspect, c.y-b.y)
    length = math.hypot(*u)*math.hypot(*v)
    if length < 1e-6:
        return 0.0
    return math.degrees(math.acos(max(-1, min(1, (u[0]*v[0]+u[1]*v[1])/length))))


def hand_geometry(points, aspect):
    """Kalibrasyon ve canlı kontrol aynı ölçüleri kullanır."""
    angles = [joint_angle(points[a],points[b],points[c],aspect) for a,b,c in JOINTS]
    # Profil görünümünde 5 ve 17 üst üste gelebilir.
    width = span(points,5,17,aspect)
    floor = PROFILE_RATIO*span(points,0,9,aspect)
    scale = max(width,floor,1e-6)
    angles,pinch,gap = depth_features(points,angles,span(points,4,8,aspect)/scale,
                                      span(points,8,12,aspect)/scale,width < floor)
    return angles,pinch,gap,scale


def session_profiles():
    profiles,missing = load_profile_sources()
    return profiles,{side:SessionFit() for side in missing}


def sample_calibration(calibration_session,physical_hands,now,shape):
    calibration_hand = calibration_session.hand
    points = physical_hands.get(calibration_hand)
    row = None
    if points and all(.02 < p.x < .98 and .02 < p.y < .98 for p in points):
        height,width = shape[:2]
        angles,pinch,gap,scale = hand_geometry(points,width/height)
        if scale*height >= 18:
            row = angles+[pinch,gap]
    return calibration_session.update(row, now)


class CameraWorker(QThread):
    season_changed = Signal(bool)
    telemetry = Signal(str)
    status = Signal(str)
    calibration_status = Signal(str)
    show_assistant = Signal()
    toggle_keyboard = Signal()
    gaze_result = Signal(object, object, bool)
    gaze_diagnostics = Signal(str, float)
    def __init__(self, camera, preview, parent=None):
        super().__init__(parent)
        self.camera, self.preview = camera, preview
        self.busy = lambda: False
        self.emergency_event = threading.Event()
        self._cursor = None
        self.inputs = InputGuard(self)
        self.season_enabled = QSettings('ZeroTouch','Preferences').value('doomsday',True,type=bool)
        self.season = Season(self.season_changed.emit)
        self.control = ClassicControl()
        self.feedback = None
        self.motion = MotionProfile()
        self.metrics = {}
        self.monitor = None
        self.hint = ''
        self.keyboard_active = False
        self.keyboard_sample = None
        self.commands = Queue()
        self.sensitivity = 160
        self.gaze_enabled = False
        self.gaze_calibrating = False
        self.gaze_profile = None
        self.preview_visible = True
        self.frame_lock = threading.Lock()
        self.latest_frame = None
        self.frame_feedback = None
        self.calibrating = False
        self.tutorial_active = False
        self.tutorial_visual = None
        self.last_preview = 0
        self.last_status = 0

    def next_command(self):
        try:
            return self.commands.get_nowait()
        except Empty:
            return None

    def process_pause(self):
        self.control.pause()
        while self.next_command() is not None:
            pass
        self.calibrating = False
        self.emergency_event.clear()

    def enter_tutorial(self):
        with self.inputs.lock:
            self.tutorial_active = True
            self.inputs.stop()
            self.tutorial_visual = self.tutorial_sample = None
            self.commands.put('pause')

    def leave_tutorial(self):
        with self.inputs.lock:
            self.emergency_pause()
            self.tutorial_active = False
            self.tutorial_visual = self.tutorial_sample = None

    def publish_frame(self, image):
        if self.preview_visible:
            with self.frame_lock:
                self.latest_frame = image
                self.frame_feedback = self.feedback

    def take_frame(self, with_feedback=False):
        with self.frame_lock:
            image, self.latest_frame = self.latest_frame, None
            return (image,self.frame_feedback) if with_feedback else image

    def emergency_pause(self):
        self.emergency_event.set()
        self.inputs.stop()

    def render(self, picture, hands, vision):
        import cv2
        if not self.preview_visible:
            self.season.close()
            return
        now = time.monotonic()
        if now-self.last_preview < 1/30:
            return
        self.last_preview = now
        overlay = self.season_enabled and not (self.tutorial_active or self.calibrating) and (
            self.season.active or self.season.reserved)
        if not overlay:
            draw_hand_skeleton(picture,hands.values())
        image = rgb_frame(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB))
        if overlay:
            palms = vision.gesture_hands
            self.season.paint(image,picture,palms,now)
        self.publish_frame(image)

    def publish_status(self, message):
        now = time.monotonic()
        self.insight_status = (now,message)
        if now-self.last_status >= .2:
            self.last_status = now
            self.status.emit(message)
            if self.monitor:
                self.telemetry.emit(' • '.join(filter(None,(self.monitor.status,self.hint))))

    def run(self):
        capture = None
        performance = None
        mouse_held = False
        state = self.control
        inputs = self.inputs
        cursor = gaze = gaze_point = None
        try:
            cursor = SmoothCursor(True)
            self._cursor = cursor
            gaze = GazeEngine()
            performance = CameraPerformance()
            import cv2
            import win32api, win32con, win32gui
            import pywintypes
            self.monitor = Performance()
            capture = LatestCamera(self.camera)
            single_pinch = SinglePinch()
            history = {}
            stop_since = fist_since = held = None
            last_click = 0
            timestamp = 0
            two_origin = None
            profiles,fits = session_profiles()
            stabilizers = {key: StableHand(profiles[key]) for key in ('Right','Left')}
            pending_profile = None
            calibration_session = None
            calibration = False
            extras = ExtraGestures()
            priority = GesturePriority()
            scroll_pose_until = 0
            self.wheel_sample = None
            self.wheel_serial = 0
            self.gesture_config = load_gestures()
            self.custom_consumed = False
            custom_engine = RuleEngine()
            selection_button = SelectionButton()
            scroll_pose = TwoFingerPose()
            window_pinch = WindowPinch()
            bend_since = None
            click = ClickGesture()
            thumb_click_blocked = False
            click_message = ""
            click_until = 0
            click_anchor = pending_close = None

            suspended = False

            def freeze():
                nonlocal held, two_origin, stop_since, fist_since, pending_close, click_anchor, bend_since
                nonlocal mouse_held, extras, priority, scroll_pose, scroll_pose_until, click_until
                nonlocal stabilizers, thumb_click_blocked, suspended
                if suspended and not inputs.buttons and not inputs.keys:
                    return
                suspended = True
                inputs.stop()
                held = two_origin = stop_since = fist_since = pending_close = click_anchor = bend_since = None
                mouse_held = thumb_click_blocked = False
                click_until = scroll_pose_until = 0
                click.reset()
                selection_button.reset()
                single_pinch.reset()
                window_pinch.reset()
                self.motion.reset()
                custom_engine.states.clear()
                extras, priority, scroll_pose = ExtraGestures(), GesturePriority(), TwoFingerPose()
                stabilizers = {key:StableHand(profiles[key]) for key in profiles}

            with Vision() as vision:
                while not self.isInterruptionRequested():
                    self.feedback = None
                    if not self.season_enabled:
                        self.season.switch(False)
                        self.season.interrupt()
                    if self.emergency_event.is_set() or win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8001:
                        self.season.switch(False)
                        self.season.gesture.reset()
                        self.season.reserved = False
                        self.process_pause()
                        freeze()
                        calibration = False
                        pending_profile = None
                    ok, picture = capture.read()
                    if not ok:
                        if time.monotonic()-capture.captured_at>1.:
                            self.season.switch(False)
                        self.season.interrupt()
                        state.freeze(capture.status)
                        freeze()
                        self.insight_hands = (time.monotonic(),[])
                        self.hint = ''
                        if performance is not None:
                            performance.close()
                            performance = None
                        self.monitor.status = ''
                        self.metrics.update(state=capture.status,restarts=capture.restarts,fps=0)
                        self.publish_status(capture.status)
                        continue
                    if self.isInterruptionRequested():
                        break
                    original = picture
                    flipped = cv2.flip(picture,1)
                    rgb = cv2.cvtColor(flipped,cv2.COLOR_BGR2RGB)
                    gaze_rgb = rgb if self.gaze_enabled or self.gaze_calibrating else None
                    picture = fit_frame(flipped,640,480)
                    timestamp = max(timestamp+1, int(capture.captured_at*1000))
                    if gaze_rgb is not None:
                        try:
                            if self.gaze_profile is not None:
                                gaze.profile = self.gaze_profile
                                self.gaze_profile = None
                            gaze_point, feature = gaze.update(gaze_rgb,timestamp)
                            radius = float(gaze.profile.get('validation_p90_px',50)) if gaze.profile else 50
                            self.gaze_diagnostics.emit(f'{gaze.status} • Görüntü {gaze_rgb.shape[1]}×{gaze_rgb.shape[0]} • Model {gaze.inference_ms:.0f} ms',radius)
                            self.gaze_result.emit(gaze_point,None if feature is None else feature.tolist(),bool(state.ready and not self.gaze_calibrating))
                        except Exception:
                            logging.exception('Göz takibi durduruldu')
                            self.gaze_enabled = False
                            gaze_point = None
                            self.gaze_result.emit(None,None,False)
                    else:
                        gaze_point = None
                    if self.gaze_calibrating or self.calibrating or self.tutorial_active:
                        self.season.switch(False)
                        self.season.interrupt()
                    if self.gaze_calibrating:
                        state.pause()
                        freeze()
                        continue
                    self.custom_consumed = False
                    self.wheel_sample = None
                    command = self.next_command()
                    now = time.monotonic()
                    if command == 'activate' and not self.tutorial_active and not self.calibrating:
                        state.enable()
                    elif command == 'pause':
                        state.pause()
                    elif isinstance(command, tuple) and command[0] == 'sensitivity':
                        self.sensitivity = max(100,min(400,int(command[1])))
                    elif isinstance(command,tuple) and command[0] == 'hand':
                        selected = ('Right','Left') if command[1] == 'Both' else (command[1],)
                        calibration_session = AutoCalibration(selected, now)
                        state.pause()
                        calibration = self.calibrating = True
                        pending_profile = None
                        self.calibration_status.emit('Otomatik kalibrasyon başladı • Yönergeleri izleyin')
                    elif command == 'accept':
                        if pending_profile is not None:
                            if save_profiles(pending_profile):
                                profiles = pending_profile
                                fits = {}
                                stabilizers = {key:StableHand(profiles[key]) for key in ('Right','Left')}
                                pending_profile = None
                                self.calibrating = False
                                self.calibration_status.emit('Profil onaylandı ve kaydedildi')
                            else:
                                self.calibration_status.emit('Profil kaydedilemedi')
                    elif command == 'restore':
                        if restore_profiles():
                            profiles,fits = session_profiles()
                            stabilizers = {key:StableHand(profiles[key]) for key in ('Right','Left')}
                            self.calibration_status.emit('Önceki profil geri yüklendi')
                        else:
                            self.calibration_status.emit('Geçerli yedek profil bulunamadı')
                        state.pause()
                        calibration = self.calibrating = False
                        pending_profile = None
                    elif command == 'cancel':
                        calibration = self.calibrating = False
                        pending_profile = None
                        profiles,fits = session_profiles()
                        stabilizers = {key:StableHand(profiles[key]) for key in ('Right','Left')}
                        self.calibration_status.emit('Kalibrasyon iptal edildi')
                    physical_hands = vision.detect(rgb,timestamp,capture.captured_at,state.active)
                    now = time.monotonic()
                    engaged = bool(physical_hands and not state.paused) or calibration or self.tutorial_active or self.gaze_enabled
                    fresh = self.monitor.record(capture,engaged,original,self,vision)
                    self.hint = vision.environment
                    if self.metrics['idle'] and performance is not None:
                        performance.close()
                        performance = None
                    elif not self.metrics['idle'] and performance is None:
                        performance = CameraPerformance()
                    if self.tutorial_active:
                        self.tutorial_visual = (now,
                            rgb_frame(rgb),
                            [[(point.x,point.y) for point in hand] for hand in physical_hands.values()])
                    if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8001:
                        state.pause()
                        freeze()
                    if not fresh or inputs.expired or self.emergency_event.is_set():
                        self.season.interrupt()
                        state.freeze('Ölçüm gecikti • Kontrol donduruldu')
                        state.active = False
                        inputs.expired = False
                        freeze()
                        self.publish_status(state.message)
                        self.render(picture,{},vision)
                        continue
                    if calibration:
                        freeze()
                        instruction = sample_calibration(calibration_session,physical_hands,now,rgb.shape)
                        self.calibration_status.emit(instruction if physical_hands else vision.reason)
                        if calibration_session.done:
                            pending_profile = load_profiles()
                            pending_profile.update(calibration_session.result)
                            calibration = False
                        self.render(picture,physical_hands,vision)
                        self.publish_status((instruction if physical_hands else vision.reason) + ' • Komutlar kapalı')
                        self.msleep(15)
                        continue
                    if pending_profile is not None:
                        freeze()
                        self.publish_status('Profili onayla veya kalibrasyonu iptal et.')
                        self.render(picture,physical_hands,vision)
                        continue
                    for side in history.keys()-physical_hands.keys():
                        del history[side]
                        if side in fits:
                            fits[side].samples.clear()
                    quality = {}
                    for side,points in physical_hands.items():
                        if side not in history:
                            history[side] = GestureHistory()
                        quality[side] = history[side].quality(points,rgb.shape,capture.captured_at)
                    if quality and min(quality.values()) < .55:
                        state.freeze('El belirsiz • Elini biraz yaklaştır')
                        freeze()
                        self.season.interrupt()
                        self.insight_hands = (now,[])
                        self.tutorial_sample = None
                        self.feedback = ('El belirsiz',round(100*min(quality.values())),False,'Elini biraz yaklaştır')
                        self.publish_status(state.message)
                        self.render(picture,physical_hands,vision)
                        continue
                    # Reserve the pair before custom rules and cursor dispatch.
                    if self.season_enabled and not (state.paused or self.tutorial_active or self.calibrating or self.busy()):
                        palms = vision.gesture_hands
                        if self.season.consume(palms,capture.captured_at,rgb.shape[1]/rgb.shape[0]):
                            freeze()
                            state.freeze('Doomsday')
                            self.insight_hands = (now,[])
                            self.publish_status(self.season.message())
                            self.render(picture,physical_hands,vision)
                            continue
                    elif self.season.reserved:
                        self.season.gesture.reset()
                        self.season.reserved = False
                    single = len(physical_hands) == 1
                    primary = next(iter(physical_hands)) if single else 'Right'
                    right = physical_hands.get(primary)
                    left = None if single else physical_hands.get('Left')
                    profile = profiles[primary]
                    rd = ld = None
                    closing_states = {}
                    observations = {}
                    aspect = rgb.shape[1]/rgb.shape[0]
                    gaps, scales = {}, {}
                    for key, points in (('Right',right),('Left',left)):
                        if points is None:
                            continue
                        angles,pinch,gaps[key],scale = hand_geometry(points,aspect)
                        scales[key] = scale/aspect
                        physical_key = primary if key == 'Right' else 'Left'
                        if physical_key in fits and not state.paused and not self.tutorial_active:
                            fits[physical_key].learn(profiles[physical_key],angles,pinch,
                                                     quality[physical_key],capture.captured_at)
                        digits = stabilizers[physical_key].update(angles,now)
                        observations[key] = history[physical_key].observe(
                            digits,pinch,profiles[physical_key],quality[physical_key],capture.captured_at)
                        closing_states[key] = [digits[i] and angles[i] > profiles[physical_key]['close'][i] for i in range(4)]
                        description = (digits[:4],digits[4],pinch)
                        if key == 'Right':
                            rd = description
                        else:
                            ld = description
                    self.insight_hands = (now,[(name,data,prof.copy()) for name,data,prof in ((primary,rd,profile),('Left',ld,profiles['Left'])) if data is not None])
                    self.tutorial_sample = (now,rd if primary=='Right' else None,ld,
                        (right[8].x,right[8].y) if right else None,
                        palm_center(left) if left else None,profile.copy(),profiles['Left'].copy())
                    both_fists = rd and ld and not any(rd[0]) and not any(ld[0])
                    if self.tutorial_active:
                        freeze()
                        self.render(picture,physical_hands,vision)
                        continue
                    if observations:
                        labels = '   ·   '.join(
                            tr(label) if single else tr('Sağ' if key == 'Right' else 'Sol')+' '+tr(label)
                            for key,(label,_,_) in observations.items())
                        score = min(value for _,value,_ in observations.values())
                        steady = all(stable for _,_,stable in observations.values())
                        self.feedback = (labels,score,steady,'')
                    neutral = bool(rd and any(rd[0]) and rd[2] > profile['pinch_open'])
                    allowed = state.update(physical_hands,neutral,now,vision.reason)
                    if self.busy():
                        state.freeze('ZeroTouch görevi çalışıyor • Kamera kontrolü bekliyor')
                        allowed = False
                    if not allowed or not inputs.allow(capture.captured_at):
                        freeze()
                        if not state.active and not state.paused:
                            self.wheel_sample = (now,self.wheel_serial,None,state.progress)
                        for key in profiles.keys()-physical_hands.keys():
                            if stabilizers[key].initialized:
                                stabilizers[key] = StableHand(profiles[key])
                        self.publish_status(state.message)
                        self.render(picture,physical_hands,vision)
                        continue
                    suspended = False
                    disabled = set(self.gesture_config['disabled'])
                    stopping = priority.stop_latched or (ld and all(
                        not d[0] and sum(d) <= 1 for d in closing_states.values()))
                    if not self.busy() and not stopping and not both_fists and not mouse_held:
                        measured={}
                        if rd:measured[primary]=(*rd,palm_center(right))
                        if ld:measured['Left']=(*ld,palm_center(left))
                        self.custom_consumed,custom_actions=custom_engine.update(self.gesture_config,measured,profiles,now)
                        self.custom_consumed = self.custom_consumed or bool(custom_actions)
                        for custom_action in custom_actions:execute_gesture(self,custom_action)
                    else:
                        custom_engine.states.clear()

                    right_closing = closing_states.get('Right')
                    left_closing = closing_states.get('Left')
                    scroll_hand = right if single else left
                    scroll_description = rd if single else ld
                    scroll_profile = profile if single else profiles['Left']
                    two_fingers = 'scroll' not in disabled and scroll_pose.update(
                        scroll_description[0] if scroll_description else None,
                        gaps.get('Right' if single else 'Left',0.),
                        scroll_profile, now)
                    if two_fingers: scroll_pose_until = now+.18
                    scroll_reserved = 'scroll' not in disabled and now < scroll_pose_until
                    selection_candidate = bool('selection' not in disabled and not scroll_reserved and not self.keyboard_active and rd[0][0] and not any(rd[0][1:]) and not rd[1]
                                               and observations['Right'][2] and rd[2] >= profile['pinch_open']
                                               and not single_pinch.closed and not click.candidate
                                               and held is None and fist_since is None and pending_close is None
                                               and not window_pinch.closed and not (self.busy() or self.custom_consumed))
                    stop_guard, selection_pose = priority.update(right_closing,left_closing,selection_candidate,now)
                    left_pinching = bool(not scroll_reserved and ld and any(ld[0][1:]) and ld[2] < profiles['Left']['pinch_open'])
                    right_pinching = bool(rd and rd[2] < profile['pinch_open'])
                    if right_pinching or (rd and not any(rd[0])):
                        thumb_click_blocked = True
                    elif rd and rd[1]:
                        thumb_click_blocked = False
                    if stop_guard:
                        single_pinch.reset()
                        extras.left(None,now)
                        extras.swipe(None,now)
                        selection_button.reset()
                        window_pinch.reset()
                        click.reset()
                        pending_close = fist_since = held = two_origin = None
                        cursor.freeze()
                    if self.keyboard_active:
                        keyboard_right = (right[9].x,right[9].y,rd[2] < profile['pinch_close'],rd[2] > profile['pinch_open']) if not stop_guard and not (self.busy() or self.custom_consumed) else None
                        keyboard_left = (left[9].x,left[9].y) if left and ld[2] < profiles['Left']['pinch_close'] else None
                        self.keyboard_sample = (now,keyboard_right,keyboard_left)
                    pinch_click_allowed = bool('pinch' not in disabled and not scroll_reserved and left and not stop_guard
                                              and held is None and pending_close is None and fist_since is None and not (self.busy() or self.custom_consumed)
                                              and not right_pinching and any(ld[0][1:]) and rd and rd[0][0])
                    selection_pose, left_clicked = selection_button.update(
                        pinch_click_allowed, ld[2] if ld else None,
                        profiles['Left']['pinch_close'], selection_pose,
                        open_limit=profiles['Left']['pinch_open'], now=now)
                    if mouse_held and not selection_pose:
                        if not self.preview:
                            inputs.mouse(win32con.MOUSEEVENTF_LEFTUP,0,0,0,0)
                        mouse_held = False
                    if left_clicked:
                        click_message, click_until = "Sol tık", now+1
                        if not self.preview:
                            cursor.freeze()
                            inputs.click()
                    if selection_pose and not mouse_held:
                        if not self.preview:
                            inputs.mouse(win32con.MOUSEEVENTF_LEFTDOWN,0,0,0,0)
                        mouse_held = True
                    motion = None
                    if not stop_guard and not (self.busy() or self.custom_consumed):
                        # Wheel uses the left fist without suspending right-hand controls.
                        left_fist_allowed = 'left_fist' not in disabled and not scroll_reserved
                        action = extras.left(not any(ld[0]) if ld and left_fist_allowed
                                             and (any(ld[0]) or observations['Left'][2]) else None, now)
                        if action:
                            click_message = 'ZeroTouch öne getirildi' if action == 'show' else 'Kolay işlem tekerleği'
                            click_until = now+1
                            if action == 'wheel':
                                self.wheel_serial += 1
                            elif not self.preview:
                                inputs.perform(self.show_assistant.emit)
                        wheel_point = palm_center(left) if extras.left_start is not None and extras.left_done else None
                        wheel_progress = min(1.,(now-extras.left_start)/.6) if extras.left_start is not None else 0.
                        self.wheel_sample = (now,self.wheel_serial,wheel_point,wheel_progress)
                        motion = extras.swipe(palm_center(scroll_hand) if 'scroll' not in disabled and two_fingers and not left_pinching and not right_pinching and not selection_pose and held is None and pending_close is None and fist_since is None else None,now)
                        if motion:
                            click_message = ('Sonraki sekme' if motion[1] > 0 else 'Önceki sekme') if motion[0] == 'tab' else 'Kaydırma'
                            click_until = now+1
                        if motion and not self.preview:
                            kind, value = motion
                            if kind == 'scroll':
                                inputs.mouse(win32con.MOUSEEVENTF_WHEEL,0,0,value,0)
                            else:
                                keys = [win32con.VK_CONTROL] + ([win32con.VK_SHIFT] if value < 0 else []) + [win32con.VK_TAB]
                                inputs.chord(keys)
                    else:
                        extras.left(None,now)
                        extras.swipe(None,now)
                    if both_fists:
                        window_pinch.reset()
                        pending_close = None
                        click.reset()
                        stop_since = stop_since or now
                        self.wheel_sample = (now,self.wheel_serial,None,min(1.,now-stop_since))
                        held = fist_since = two_origin = None
                        message = f'Kontrolü durdurma: {min(1, now-stop_since):.1f}/1 sn'
                        if now-stop_since >= 1:
                            state.pause()
                            freeze()
                            self.publish_status(state.message)
                            self.render(picture,physical_hands,vision)
                            continue
                    else:
                        stop_since = None
                        message = 'Durdurma öncelikli • Devam etmek için iki elinizi açın' if stop_guard else 'Kontrol aktif'
                    if self.custom_consumed:
                        cursor.freeze()
                        if mouse_held and not self.preview:
                            inputs.mouse(win32con.MOUSEEVENTF_LEFTUP,0,0,0,0)
                        mouse_held=False
                        held=fist_since=two_origin=pending_close=None
                        click.reset();single_pinch.reset();window_pinch.reset();selection_button.reset()
                        self.wheel_sample=(now,self.wheel_serial,None,0.)
                        self.publish_status('Özel jest algılanıyor')
                        self.render(picture,physical_hands,vision)
                        continue
                    if not stop_guard and not both_fists:
                        fingers, thumb, pinch = rd
                        fist = not any(fingers)
                        if fist and 'fist' not in disabled and observations['Right'][2]:
                            pending_close = None
                            if fist_since is None:
                                fist_since = now
                        elif fist_since is not None:
                            duration = now-fist_since
                            # Parmaklar aynı karede açılmaz. Yumruğun bittiği anı
                            # kaydet, açık avucu ayrı bir geçiş olarak bekle.
                            pending_close = now if .15 <= duration <= .45 else None
                            fist_since = None
                        if 'fist' in disabled: pending_close = None
                        if pending_close is not None:
                            released = pending_close
                            if now-released > .3:
                                pending_close = None
                            elif all(fingers):
                                pending_close = None
                                click.reset()
                                click_message, click_until = 'Ekran klavyesi', now+1
                                if not self.preview:
                                    inputs.perform(self.toggle_keyboard.emit)
                        if fist_since is not None and (not self.wheel_sample or self.wheel_sample[3] == 0):
                            self.wheel_sample = (now,self.wheel_serial,None,min(1.,(now-fist_since)/.45))
                        center = (right[9].x, right[9].y)
                        pinch_action = None
                        if 'pinch' in disabled or (self.keyboard_active and not single) or fist or selection_pose or pending_close is not None or (single and scroll_reserved):
                            window_pinch.reset(); single_pinch.reset()
                        elif single:
                            pinch_action = single_pinch.update(pinch,profile['pinch_close'],profile['pinch_open'],center,now,scale=scales['Right'])
                        else:
                            pinch_action = window_pinch.update(
                                pinch, profile['pinch_close'], profile['pinch_open'], center, now,
                                win32gui.GetForegroundWindow(),
                                both=selection_button.pinching or two_fingers,
                                scale=scales['Right'])
                        if pinch_action == 'pending' and (not self.wheel_sample or self.wheel_sample[3] == 0):
                            pinch_timer = single_pinch if single else window_pinch
                            self.wheel_sample = (now,self.wheel_serial,None,min(1.,(now-pinch_timer.started)/pinch_timer.HOLD))
                        if pinch_action == 'click':
                            click.reset(); last_click = now
                            click_message, click_until = 'Sol tık', now+1
                            if not self.preview:
                                cursor.freeze()
                                inputs.click()
                        if pinch_action == 'toggle':
                            held = two_origin = None
                            click.reset()
                            window = window_pinch.window
                            click_message, click_until = 'Pencere büyütme / geri yükleme', now+1
                            if not self.preview and window and win32gui.IsWindow(window):
                                try:
                                    maximized = win32gui.GetWindowPlacement(window)[1] == win32con.SW_SHOWMAXIMIZED
                                    inputs.perform(win32gui.ShowWindow,window,win32con.SW_RESTORE if maximized else win32con.SW_MAXIMIZE)
                                except pywintypes.error as exc:
                                    logging.exception('Pencere boyutu değiştirilemedi')
                                    click_message, click_until = f'Pencere boyutu değiştirilemedi: {exc}',now+3
                        dragging = not self.keyboard_active and pending_close is None and not selection_pose and pinch_action == 'drag'
                        if dragging:
                            click.reset()
                            message = "Pencere tutuluyor • Açınca bırakılır"
                            left_point = (left[9].x,left[9].y) if left else None
                            left_move = not single and right_pinching and two_fingers
                            mode = 'corners' if left and selection_button.pinching else 'left_move' if left_move else 'right_move'
                            message = {'left_move':'Sol iki parmak • Pencere taşıma',
                                       'corners':'Sol üst / sağ alt köşe • Serbest boyutlandırma',
                                       'right_move':'Pencere tutuluyor • Açınca bırakılır'}[mode]
                            try:
                                held, two_origin = drag_window(held,two_origin,center,left_point,mode,inputs)
                            except pywintypes.error as exc:
                                logging.info('Pencere taşıma sona erdi: %s',exc)
                                held = two_origin = None
                            if held is None:
                                state.pause()
                                freeze()
                                self.publish_status('Pencere kullanılamıyor • Kontrol duraklatıldı')
                                continue
                        else:
                            held = two_origin = None
                            bending = ('thumb' not in disabled and not self.keyboard_active and not thumb
                                       and fingers[0] and sum(fingers[1:]) >= 2 and not right_pinching
                                       and not scroll_reserved and observations['Right'][2])
                            bending = bending and not selection_pose
                            bend_since = (bend_since or now) if bending else None
                            anchor_due = bend_since is not None and now-bend_since >= .05
                            if anchor_due and click_anchor is None:
                                click_anchor = cursor.freeze()
                                if not self.preview:
                                    inputs.perform(win32api.SetCursorPos,click_anchor)
                            if 'thumb' in disabled or thumb_click_blocked or self.keyboard_active or left_clicked or left_pinching or motion or pinch_action in ('pending','toggle','click') or pending_close is not None or selection_pose or fist or right_pinching or scroll_reserved or (not thumb and not bending):
                                click.reset()
                                button_name = None
                            else:
                                button_name = click.update(fingers, thumb, now)
                            if button_name:
                                last_click = now
                                click_message = "Sağ tık" if button_name == 'right' else "Sol tık"
                                click_until = now+1
                                if not self.preview:
                                    if click_anchor is not None:
                                        inputs.perform(win32api.SetCursorPos,click_anchor)
                                    inputs.click(right=button_name=='right')
                            if click.candidate:
                                message = "Tıklama için parmağınızı yeniden açın"
                            elif now < click_until:
                                message = click_message
                            if 'cursor' not in disabled and not (single and scroll_reserved) and (selection_pose or (fingers[0] and pinch > profile['pinch_open'] and now-last_click > .15 and not anchor_due)):
                                click_anchor = None
                                target = self.motion.target(right,primary,self.sensitivity,now)
                                inputs.perform(cursor.move,desktop_point(target))
                    if held is not None or both_fists or stop_guard:
                        cursor.freeze()
                        click_anchor = None
                    if now < click_until:
                        message = click_message
                    elif selection_pose:
                        message = 'Seçim / sürükleme'
                    elif two_fingers and held is None:
                        message = 'İki parmak'
                    elif held is None and (right_pinching or left_pinching):
                        message = 'Kıskaç'
                    mode_label = ('Tek el: '+('Sol' if primary=='Left' else 'Sağ')) if single else 'Çift el'
                    self.publish_status(('DENEME • ' if self.preview else '')+mode_label+' • '+message)
                    self.render(picture,physical_hands,vision)
        except Exception as exc:
            logging.exception("Kamera kontrolü beklenmeyen hata")
            self.status.emit(f'Kamera kontrolü durdu: {exc}')
        finally:
            self.calibrating = False
            for resource in (inputs, cursor, capture, gaze, performance, self.monitor, self.season):
                if resource is None:
                    continue
                try:
                    if resource is inputs:
                        inputs.stop()
                    elif resource is capture:
                        capture.release()
                    else:
                        resource.close()
                except Exception:
                    logging.exception('Kamera kaynağı kapatılamadı')


class CameraPreview(QLabel):
    """Kamera görüntüsünü en boy oranını koruyarak gösterir."""
    def __init__(self, text):
        super().__init__(text)
        self.current_frame = None
        self.feedback = None

    def set_frame(self, image, feedback=None):
        self.current_frame = image
        self.feedback = feedback
        self.update()

    def draw_feedback(self, painter, bounds):
        label,score,stable,hint = self.feedback
        painter.save()
        font = painter.font()
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)
        title = tr(label)+'   ·   '+tr('Güven')+f' {score}/100'
        hint = tr(hint)
        metrics = painter.fontMetrics()
        width = min(int(bounds.width())-32,max(220,metrics.horizontalAdvance(title)+32,
                                              metrics.horizontalAdvance(hint)+32))
        if width < 64:
            painter.restore()
            return
        height = 64 if hint else 44
        painter.setPen(Qt.NoPen)
        painter.setBrush(tone(8,226))
        painter.drawRoundedRect(QRectF(16,16,width,height),12,12)
        painter.setPen(tone(96))
        painter.drawText(30,38,metrics.elidedText(title,Qt.ElideRight,width-28))
        if hint:
            font.setBold(False)
            painter.setFont(font)
            painter.setPen(tone(85))
            painter.drawText(30,58,metrics.elidedText(hint,Qt.ElideRight,width-28))
        painter.fillRect(QRectF(30,height+4,width-28,3),tone(38))
        painter.fillRect(QRectF(30,height+4,(width-28)*score/100,3),tone(76 if stable else 51))
        painter.restore()

    def paintEvent(self, event):
        if self.current_frame is None and self.objectName() != 'preview':
            super().paintEvent(event)
            return
        bounds = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        frame = QPainterPath()
        frame.addRoundedRect(bounds, 22, 22)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setClipPath(frame)
            if self.current_frame is None:
                title, _, hint = self.text().partition('\n')
                draw_standby(painter, bounds, title, hint)
            else:
                painter.fillRect(bounds, tone(7))
                size = self.current_frame.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
                x = (self.width()-size.width())//2
                y = (self.height()-size.height())//2
                painter.setRenderHint(QPainter.SmoothPixmapTransform)
                painter.drawImage(QRect(x,y,size.width(),size.height()),self.current_frame)
                if self.feedback:
                    self.draw_feedback(painter,bounds)
            painter.setClipping(False)
            painter.setPen(QPen(tone(86, 72), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(frame)


class KameraPanel(QWidget):
    def __init__(self, ai=None, parent=None):
        super().__init__(parent)
        self.ai = ai
        self.worker = None
        self.stop_requested = False
        from .ekran_klavyesi import Keyboard
        self.keyboard = Keyboard()
        self.keyboard.visibility_changed.connect(self.keyboard_visibility)
        self.preview_timer = QTimer(self)
        self.preview_timer.setInterval(33)
        self.preview_timer.timeout.connect(self.refresh_preview)
        self.gaze_overlay = GazeOverlay()
        self.gaze_calibration = None
        self.gaze_radius = 50
        self.gaze_info = "Göz kalibrasyonu gerekli"
        self.settings = QSettings("ZeroTouch", "KameraKontrolu")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Kamera Kontrolü'))
        self.image = CameraPreview('Kamerayı başlatın. Görüntüler cihazınızda işlenir.')
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setMinimumSize(640,360)
        layout.addWidget(self.image,1)
        self.status = QLabel('Hazır • Acil durdurma: Esc')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.camera = QSpinBox()
        self.camera.setRange(0,10)
        self.camera.setPrefix('Kamera ')
        self.preview = QCheckBox('Deneme modu (komut göndermez)')
        self.preview.setChecked(True)
        self.start = QPushButton('Kamerayı başlat')
        self.stop = QPushButton('Kamerayı kapat')
        for widget in (self.camera,self.preview,self.start,self.stop):
            row.addWidget(widget)
        layout.addLayout(row)
        gaze_row=QHBoxLayout()
        self.gaze_toggle=QCheckBox('Göz teşhisi (imleci etkilemez)')
        self.gaze_square=QCheckBox('Bakış karesini göster')
        self.gaze_square.setChecked(self.settings.value("gaze_square",True,type=bool))
        self.settings.setValue("gaze_enabled",False)
        self.gaze_toggle.setChecked(False)
        self.gaze_toggle.toggled.connect(self.set_gaze)
        self.gaze_square.toggled.connect(self.set_gaze_square)
        gaze_button=QPushButton('Göz kalibrasyonu')
        for control in (self.gaze_toggle,self.gaze_square,gaze_button):
            control.setEnabled(gaze_available())
        gaze_button.clicked.connect(self.calibrate_gaze)
        for widget in (self.gaze_toggle,self.gaze_square,gaze_button):
            gaze_row.addWidget(widget)
        layout.addLayout(gaze_row)
        self.gaze_status = QLabel("Göz desteğini açın ve göz kalibrasyonunu tamamlayın.")
        layout.addWidget(self.gaze_status)
        sensitivity_row = QHBoxLayout()
        sensitivity_row.addWidget(QLabel('İmleç hassasiyeti'))
        self.sensitivity = QSpinBox()
        self.sensitivity.setRange(100,400)
        self.sensitivity.setSingleStep(10)
        self.sensitivity.setSuffix(' %')
        self.sensitivity.setValue(self.settings.value('sensitivity',160,type=int))
        self.sensitivity.setToolTip(tr('Değer yükseldikçe ekranı daha küçük el hareketleriyle dolaşırsınız.'))
        self.sensitivity.valueChanged.connect(self.change_sensitivity)
        sensitivity_row.addWidget(self.sensitivity)
        sensitivity_row.addWidget(QLabel('Elinizi görüntünün sağ orta bölgesinde tutun.'))
        layout.addLayout(sensitivity_row)
        self.start.clicked.connect(self.begin)
        self.stop.clicked.connect(self.request_stop)
        self.calibration_label = QLabel('Kayıtlı kalibrasyon yüklenecek. Yeniden kalibre edebilirsiniz.' if PROFILE.exists() else 'Kalibrasyon isteğe bağlıdır. Kamera açıkken elini rahatça açman yeterli.')
        self.calibration_label.setWordWrap(True)
        layout.addWidget(self.calibration_label)
        calibration_row = QGridLayout()
        self.hand_choice = QComboBox()
        self.hand_choice.addItem('İki el • Önce sağ, sonra sol','Both')
        self.hand_choice.addItem('Yalnız sağ el','Right')
        self.hand_choice.addItem('Yalnız sol el','Left')
        calibration_row.addWidget(self.hand_choice,0,0,1,2)
        for index, (title, command) in enumerate((('Kalibrasyonu başlat','start'),('Önceki profile dön','restore'),('Profili onayla','accept'),('Kalibrasyonu iptal et','cancel'))):
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, value=command: self.calibration_command(value))
            calibration_row.addWidget(button,1+index//2,index%2)
        layout.addLayout(calibration_row)
        self.advanced = QDialog(self)
        self.advanced.setWindowTitle(tr('Kamera ayarları'))
        advanced_layout = QVBoxLayout(self.advanced)
        advanced_layout.setContentsMargins(24,24,24,24);advanced_layout.setSpacing(16)
        tabs = QTabWidget()
        advanced_layout.addWidget(tabs)
        for title, items in (
            ('İmleç', (sensitivity_row,)),
            ('El kalibrasyonu', (self.calibration_label, calibration_row)),
            ('Göz teşhisi', (gaze_row, self.gaze_status)),
        ):
            page = QWidget()
            page_layout = QVBoxLayout(page)
            for item in items:
                if isinstance(item,QWidget):
                    layout.removeWidget(item)
                    page_layout.addWidget(item)
                else:
                    layout.removeItem(item)
                    page_layout.addLayout(item)
            tabs.addTab(page,title)
        close_settings = QPushButton('Kapat')
        close_settings.clicked.connect(self.advanced.hide)
        advanced_layout.addWidget(close_settings)
        more = QPushButton('⋯ Ayarlar')
        more.clicked.connect(self.advanced.show)
        row.addWidget(more)
        self.stop.setEnabled(False)


    def refresh_preview(self):
        if self.worker is None:
            return
        self.worker.inputs.watchdog()
        self.keyboard.consume_gesture(self.worker.keyboard_sample if self.worker.inputs.valid() else None)
        visible = self.image.isVisible() and not self.window().isMinimized()
        self.worker.preview_visible = visible
        image,feedback = self.worker.take_frame(with_feedback=True)
        if visible and image is not None:
            self.image.set_frame(image,feedback)

    def set_gaze_square(self,enabled):
        self.settings.setValue("gaze_square",enabled)
        if not enabled:
            self.gaze_overlay.hide()

    def set_gaze(self,enabled):
        self.settings.setValue("gaze_enabled",enabled)
        if self.worker:
            self.worker.gaze_enabled=enabled
        if not enabled:
            self.gaze_overlay.hide()

    def receive_gaze_diagnostics(self,info,radius):
        self.gaze_info=info
        self.gaze_radius=radius

    def receive_gaze(self,point,feature,active):
        if self.gaze_calibration and self.gaze_calibration.isVisible():
            self.gaze_calibration.sample(feature)
        if not self.gaze_toggle.isChecked():
            self.gaze_status.setText('Göz desteği kapalı')
        elif point is None:
            self.gaze_status.setText(self.gaze_info)
        elif not active:
            self.gaze_status.setText(self.gaze_info)
        else:
            self.gaze_status.setText(self.gaze_info + ('' if self.gaze_square.isChecked() else ' • Kare gizli'))
        if not (self.gaze_calibration and self.gaze_calibration.isVisible()) and point is not None and self.gaze_toggle.isChecked() and self.gaze_square.isChecked():
            self.gaze_overlay.place(point,self.gaze_radius)
        else:
            self.gaze_overlay.hide()

    def calibrate_gaze(self):
        if not self.worker or not self.worker.isRunning():
            self.status.setText('Önce kamerayı başlatın.')
            return
        if not gaze_available():
            self.gaze_status.setText('Göz modeli yüklü değil.')
            return
        if self.gaze_calibration and self.gaze_calibration.isVisible():
            return
        self.worker.gaze_calibrating=True
        self.gaze_overlay.hide()
        self.gaze_calibration=GazeCalibration(self.save_gaze)
        self.gaze_calibration.finished.connect(self.end_gaze_calibration)

    def end_gaze_calibration(self):
        if self.worker:
            self.worker.gaze_calibrating=False

    def save_gaze(self,profile):
        self.worker.gaze_profile=profile
        self.gaze_toggle.setChecked(True)
        self.status.setText('Göz doğrulaması kaydedildi. Teşhis karesi hata alanını gösterir; imleç etkisi kapalı.')

    def change_sensitivity(self, value):
        self.settings.setValue("sensitivity",value)
        if self.worker and self.worker.isRunning():
            self.worker.commands.put(("sensitivity",value))

    def calibration_command(self, command):
        if self.worker and self.worker.isRunning():
            if command == 'start':
                self.worker.calibrating = True
            self.worker.commands.put(('hand',self.hand_choice.currentData()) if command == 'start' else command)
        else:
            self.calibration_label.setText('Önce kamerayı başlatın.')

    def begin(self):
        if self.worker and self.worker.isRunning():
            return
        if self.worker is not None:
            self.worker.deleteLater()
        self.stop_requested = False
        self.worker = CameraWorker(self.camera.value(),self.preview.isChecked(),self)
        self.worker.sensitivity = self.sensitivity.value()
        self.worker.motion.fatigue = self.settings.value("fatigue",False,type=bool)
        self.worker.motion.adaptive = self.settings.value("adaptive_cursor",True,type=bool)
        self.worker.gaze_enabled=self.gaze_toggle.isChecked()
        self.worker.gaze_result.connect(self.receive_gaze)
        self.worker.gaze_diagnostics.connect(self.receive_gaze_diagnostics)
        self.worker.finished.connect(self.gaze_overlay.hide)
        if self.ai is not None:
            self.worker.busy = lambda: self.ai.mesgul
        self.preview_timer.start()
        if hasattr(self,'season_changed'):
            self.worker.season_changed.connect(self.season_changed)
        self.worker.status.connect(self.status.setText)
        self.worker.show_assistant.connect(self.bring_forward)
        self.worker.toggle_keyboard.connect(self.gesture_keyboard)
        self.worker.calibration_status.connect(self.calibration_label.setText)
        self.worker.finished.connect(self.worker_finished)
        self.start.setEnabled(False)
        self.stop.setEnabled(True)
        self.camera.setEnabled(False)
        self.preview.setEnabled(False)
        self.worker.finished.connect(lambda: self.camera.setEnabled(True))
        self.worker.finished.connect(lambda: self.preview.setEnabled(True))
        self.worker.keyboard_active = self.keyboard.isVisible()
        self.worker.start()

    def gesture_keyboard(self):
        if self.sender() is self.worker and self.worker.inputs.can_send():
            self.toggle_keyboard()

    def keyboard_visibility(self, visible):
        if self.worker: self.worker.keyboard_active = visible

    def toggle_keyboard(self):
        self.keyboard.setVisible(not self.keyboard.isVisible())
        if self.worker: self.worker.keyboard_active = self.keyboard.isVisible()

    def bring_forward(self):
        window = self.window()
        window.showNormal()
        window.raise_()
        window.activateWindow()

    def request_stop(self):
        self.keyboard.hide()
        self.gaze_overlay.hide()
        if self.gaze_calibration:
            self.gaze_calibration.close()
        if self.worker and self.worker.isRunning():
            self.stop_requested = True
            self.worker.emergency_pause()
            self.worker.requestInterruption()
            self.stop.setEnabled(False)
            self.status.setText('Kamera kapatılıyor…')

    def worker_finished(self):
        self.keyboard.hide()
        self.preview_timer.stop()
        self.start.setEnabled(True)
        self.stop.setEnabled(False)
        self.gaze_overlay.hide()
        if self.gaze_calibration:
            self.gaze_calibration.close()
        if self.stop_requested:
            self.stop_requested = False
            self.status.setText('Kamera kapalı')

    def shutdown(self):
        self.keyboard.hide()
        self.preview_timer.stop()
        self.gaze_overlay.hide()
        if self.gaze_calibration:
            self.gaze_calibration.close()
        if self.worker:
            self.worker.emergency_pause()
            self.worker.requestInterruption()
            self.worker.wait(3000)
