"""Relative window geometry; hands act as independent opposite corners."""
def corner_rect(rect, left_start, right_start, left, right, screen, minimum=(200,120)):
    out=[]
    for axis in (0,1):
        dl=(left[axis]-left_start[axis])*screen[axis]
        dr=(right[axis]-right_start[axis])*screen[axis]
        low=rect[axis]+round(dl)
        high=rect[axis+2]+round(dr)
        if high-low<minimum[axis]:
            if abs(dl)>abs(dr): low=high-minimum[axis]
            else: high=low+minimum[axis]
        out.append((low,high))
    return out[0][0],out[1][0],out[0][1],out[1][1]

def translate_rect(rect, start, point, screen):
    dx=round((point[0]-start[0])*screen[0]); dy=round((point[1]-start[1])*screen[1])
    return rect[0]+dx,rect[1]+dy,rect[2]+dx,rect[3]+dy

class WindowGeometry:
    """Re-anchor on gesture change so switching hands never jumps the window."""
    def __init__(self): self.mode=None
    def update(self,mode,rect,right,left,screen,minimum=(200,120)):
        if mode!=self.mode:
            self.mode=mode; self.rect=tuple(rect); self.right=right; self.left=left
        if mode=='corners':
            return corner_rect(self.rect,self.left,self.right,left,right,screen,minimum)
        point=left if mode=='left_move' else right
        start=self.left if mode=='left_move' else self.right
        return translate_rect(self.rect,start,point,screen)


def desktop_bounds():
    import win32api
    import win32con
    return tuple(win32api.GetSystemMetrics(metric) for metric in (
        win32con.SM_XVIRTUALSCREEN, win32con.SM_YVIRTUALSCREEN,
        win32con.SM_CXVIRTUALSCREEN, win32con.SM_CYVIRTUALSCREEN))


def desktop_point(target, bounds=None):
    x,y,w,h = desktop_bounds() if bounds is None else bounds
    return x+round(target[0]*(w-1)), y+round(target[1]*(h-1))


def drag_window(held, geometry, center, left_point, mode, inputs):
    """Only retain a handle while its window still exists."""
    import win32con, win32gui
    window = held if held is not None else win32gui.GetForegroundWindow()
    if not window or not win32gui.IsWindow(window):
        return None, None
    if held is None:
        if win32gui.GetWindowPlacement(window)[1] == win32con.SW_SHOWMAXIMIZED:
            inputs.perform(win32gui.ShowWindow, window, win32con.SW_RESTORE)
        geometry = WindowGeometry()
        geometry.screen = desktop_bounds()[2:]
    rect = win32gui.GetWindowRect(window)
    x,y,right,bottom = geometry.update(mode,rect,center,left_point,geometry.screen)
    flags = win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | 0x4000
    inputs.perform(win32gui.SetWindowPos,window,0,x,y,right-x,bottom-y,flags)
    return window, geometry
