import os,json,tempfile,shutil,threading
_YAZMA_KILIDI=threading.RLock()

def _oku(yol, varsayilan):
    if os.path.exists(yol):
        try:
            with open(yol, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return varsayilan

def _yaz(yol, veri, yedek=False, **json_ayarlari):
    """Tek süreçte sıralı, benzersiz geçici dosya ve atomik yer değiştirme."""
    gecici = None
    try:
        with _YAZMA_KILIDI:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=os.path.dirname(os.path.abspath(yol)), delete=False, suffix='.tmp') as f:
                gecici = f.name
                json.dump(veri, f, ensure_ascii=False, **json_ayarlari)
                f.flush()
                os.fsync(f.fileno())
            if yedek and os.path.exists(yol):
                # Bozuk kaynak dosyayı doğrulanmış yedeğin üstüne kopyalama.
                with open(yol,encoding='utf-8') as f: json.load(f)
                for i in (2,1):
                    source = str(yol)+f'.bak{i}'
                    if os.path.exists(source): os.replace(source,str(yol)+f'.bak{i+1}')
                shutil.copy2(yol,str(yol)+'.bak1')
            os.replace(gecici,yol)
            gecici = None
        return True
    except (OSError,ValueError,TypeError):
        return False
    finally:
        if gecici and os.path.exists(gecici):
            try: os.unlink(gecici)
            except OSError: pass
