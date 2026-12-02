print("🚀 Controller dosyası yükleniyor...", flush=True)

import socket
import threading
import math
import requests
import random

print("📦 Import edildi", flush=True)

LEG_DEBUG = False
_leg_log_t = {"L": -1.0, "R": -1.0}

fb_pitch_manual = 0.0

# ============================================================
# ERKEN TANIMLAR (IM_ARMS hatasını önlemek için)
# ============================================================
IM_ARMS = False
IM_TORSO = False

import os
import sys

# ============================================================
# WEBOTS CONTROLLER PATH
# ============================================================

# Webots'un gerçek kurulum dizini
WEBOTS_HOME = r"C:\Users\mjyuh\AppData\Local\Programs\Webots"

os.environ["WEBOTS_HOME"] = WEBOTS_HOME

# Webots Python Controller API
ctrl_path = os.path.join(WEBOTS_HOME, "lib", "controller", "python")

# controller.dll ve bağımlılıklar için PATH (Windows'ta import için gerekli)
lib_path = os.path.join(WEBOTS_HOME, "lib", "controller")
mingw_path = os.path.join(WEBOTS_HOME, "msys64", "mingw64", "bin")
os.environ["PATH"] = lib_path + os.pathsep + mingw_path + os.pathsep + os.environ["PATH"]

# Python 3.8+ Windows'ta DLL klasörlerini ayrıca eklemek gerekir
if hasattr(os, "add_dll_directory"):
    for p in (lib_path, mingw_path):
        if os.path.isdir(p):
            os.add_dll_directory(p)

print(f"🌐 WEBOTS_HOME: {WEBOTS_HOME}", flush=True)
print(f"📂 Controller path: {ctrl_path}", flush=True)
print(f"📂 Controller klasörü mevcut: {os.path.exists(ctrl_path)}", flush=True)

if not os.path.exists(ctrl_path):
    raise FileNotFoundError(
        f"Webots Controller Python klasörü bulunamadı: {ctrl_path}"
    )

if ctrl_path not in sys.path:
    sys.path.insert(0, ctrl_path)

try:
    from controller import Supervisor, Node

    print("✅ Supervisor import edildi", flush=True)
    print("✅ Node import edildi", flush=True)

except ImportError as e:
    print(f"❌ Webots Controller import hatası: {e}", flush=True)
    raise

# ============================================================
# SUPERVISOR TEST
# ============================================================

print("🤖 Webots Supervisor API hazır.", flush=True)

# ============================================================
# GENEL AYARLAR
# ============================================================

PC_AGENT_URL = "http://127.0.0.1:5051"

# ============================================================
# ACİL DURUM / YERDE YATAN KİŞİ KONTROLÜ
# ============================================================

fall_check = {
    "active": False,      # acil durum aktif mi?
    "time": 0.0,          # ne zaman başladı?
}
FALL_CHECK_TIMEOUT = 30.0   # 30 saniye içinde "iyiyim" gelmezse acil durum devam eder

# True: açılışta robot kendi kendine ileri yürür. False: durur, komut bekler.
AUTO_START_WALK = False

TEST_AIR = False   # True: robot havada sabitlenir, sadece bacak şekline bakılır

# True: bacak motoru olsa bile yürümeyi supervisor ile kaydırarak yap.
# InMoov'un şimdilik bacağı yok; bacak eklenince otomatik gerçek adım moduna geçer.
FORCE_SLIDE_WALK = False

# True: InMoov eklemlerini tek tek oynatır (hangisi ne yapıyor görmek için)
CALIBRATE = False



# ---- InMoov kayarak yürüme (bacak yokken) ----
WALK_SPEED = 0.20          # m/s
TURN_SPEED = 0.8           # rad/s
FRONT_YAW = -1.5708          # yanlış yöne yürüyorsa: 3.14159 (geri), 1.5708 (yan)
SLIDE_TURN_SIGN = 1.0      # TURN_LEFT sağa dönüyorsa -1.0 yap

# ---- InMoov kol / el ayarları ----
JOINT_SPEED = 1.5          # eklem hızı (rad/s), yumuşak hareket
IM_ARM_SIGN = {"left": 1.0, "right": 1.0}   # bir kol ters yöne gidiyorsa -1.0
SHOULDER_FWD_SIGN = 1.0    # kol öne yerine arkaya kalkıyorsa -1.0
FINGER_CLOSE = 0.9         # parmak kapanma oranı (0-1)
TORSO_BEND = 0.30          # SIT gövde eğimi (rad)
CROUCH_BEND = 0.20         # CROUCH gövde eğimi (rad)

# ---- InMoov jest katmanı ayarları (YENİ) ----
# Kol yana açılırken ters yöne gidiyorsa ilgili tarafın işaretini değiştir.
SHOULDER_SIDE_SIGN = {"left": 1.0, "right": -1.0}
TORSO_SIDE_SIGN = 1.0      # TORSO_LEFT sağa eğiyorsa -1.0 yap (lowStom, yana eğilme)
TORSO_TWIST_SIGN = 1.0     # TWIST_LEFT sağa dönüyorsa -1.0 yap (topStom, gövde burma)
HEAD_YAW_SIGN = 1.0        # LOOK_LEFT sağa bakıyorsa -1.0 yap
HEAD_PITCH_SIGN = 1.0      # LOOK_UP aşağı bakıyorsa -1.0 yap
GESTURE_TIME = 2.0         # jest tamamlandı sayılma süresi (sn) → GESTURE_DONE
FINGER_WAVE_FREQ = 0.8     # parmak dalgası frekansı (Hz)
BOW_HOLD = 1.5             # BOW: eğik kalma süresi (sn)
# ---- YENİ: Baş sallama / göz / çene / bilek / animasyon jestleri ----
NOD_TIME = 1.2              # Baş sallama (evet) süresi (sn)
NOD_AMP = 0.25              # Baş sallama genliği (rad)
SHAKE_TIME = 1.2            # Baş sallama (hayır) süresi (sn)
SHAKE_AMP = 0.35            # Baş sallama (hayır) genliği (rad)
BOX_TIME = 3.0              # Boks animasyonu süresi (sn)
DANCE_TIME = 4.0            # Dans animasyonu süresi (sn)

print("=" * 60, flush=True)

# ============================================================
# ROBOT
# ============================================================

robot = Supervisor()
timestep = int(robot.getBasicTimeStep())

# CAMERA_PATCH
for _i in range(robot.getNumberOfDevices()):
    _d = robot.getDeviceByIndex(_i)
    print("CIHAZ:", _d.getName(), _d.getNodeType(), flush=True)
camera = None
for _i in range(robot.getNumberOfDevices()):
    _d = robot.getDeviceByIndex(_i)
    if _d.getNodeType() == Node.CAMERA:
        camera = _d
        break
if camera:
    camera.enable(timestep)
else:
    print("Kamera bulunamadi", flush=True)

dt = timestep / 1000.0

# ============================================================
# CİHAZ KEŞFİ (olmayan cihaz için getDevice çağrılmaz → uyarı yok)
# ============================================================

all_devices = {}
for _i in range(robot.getNumberOfDevices()):
    try:
        _d = robot.getDeviceByIndex(_i)
        if _d:
            all_devices[_d.getName()] = _d
    except Exception as e:
        print(f"⚠️ Cihaz #{_i} okunamadı: {e}", flush=True)

print(f"📦 Webots cihaz sayısı: {len(all_devices)}", flush=True)

# ============================================================
# ROBOTIS OP3 MOTORLARI (bacak kodu ileride InMoov bacağı için kalıyor)
# ============================================================

motor_names = [
    # SOL BACAK (InMoov bacak isimleri)
    "L_hip_yaw", "L_hip_roll", "L_hip_pitch", "L_knee", "L_ankle_pitch", "L_ankle_roll",
    # SAĞ BACAK
    "R_hip_yaw", "R_hip_roll", "R_hip_pitch", "R_knee", "R_ankle_pitch", "R_ankle_roll",
    # SOL KOL (varsa kalsın, yoksa zaten InMoov kolları im_motors'a düşer)
    "ShoulderL", "ArmUpperL", "ArmLowerL",
    # SAĞ KOL
    "ShoulderR", "ArmUpperR", "ArmLowerR",
    # BOYUN / KAFA
    "Neck", "Head",
]

# Yeni bacaklarda 12 eklem kullanıyoruz (her bacak 6)
LEG_NAMES = motor_names[:12]

motors = {}
# Önce motor_names listesindeki isimleri ekle
for name in motor_names:
    if name in all_devices:
        motors[name] = all_devices[name]

# Ek olarak, InMoov bacak eklemlerini de motors sözlüğüne ekle
# (InMoovLegsSolid.proto içinden gelen L_/R_ prefixli motorlar)
for _n, _d in all_devices.items():
    if _n not in motors and (_n.startswith("L_") or _n.startswith("R_")):
        try:
            if _d.getNodeType() == Node.ROTATIONAL_MOTOR:
                motors[_n] = _d
        except Exception:
            pass

HAS_LEGS = all(n in motors for n in LEG_NAMES)
for _n in LEG_NAMES:
    if _n in motors:
        _m = motors[_n]
        print(f"🦿 {_n:14s} torque={_m.getMaxTorque():7.1f} Nm vel={_m.getMaxVelocity():5.2f} "
              f"limit=({_m.getMinPosition():+.2f},{_m.getMaxPosition():+.2f})", flush=True)
SLIDE_MODE = (not HAS_LEGS) or FORCE_SLIDE_WALK

print(f"✅ OP3/InMoov motorları: {len(motors)}/{len(motor_names)} | bacak var mı: {HAS_LEGS}", flush=True)

# ============================================================
# INMOOV MOTORLARI (OP3 olmayan tüm döner motorlar)
# ============================================================

im_motors = {}
for _n, _d in all_devices.items():
    if _n in motors:
        continue  # Zaten motors içinde olanları atla (InMoov bacakları dahil)
    try:
        if _d.getNodeType() == Node.ROTATIONAL_MOTOR:
            im_motors[_n] = _d
    except Exception:
        pass

# InMoov bacak motorlarını im_motors'tan çıkar (apply_leg onları kontrol edecek)
for _n in list(im_motors.keys()):
    if _n.startswith(("L_", "R_")):
        del im_motors[_n]

IM_ARMS = any("shoulder" in n.lower() for n in im_motors)
IM_TORSO = any("stom" in n.lower() for n in im_motors)
print(f"💪 IM_ARMS={IM_ARMS} IM_TORSO={IM_TORSO}", flush=True)

# ============================================================
# SENSÖRLER
# ============================================================

gyro = None
accel = None

for name in ["Gyro", "gyro", "IMU", "InertialUnit"]:
    if name in all_devices:
        gyro = all_devices[name]
        print(f"✅ Gyro bulundu: {name}", flush=True)
        break

for name in ["Accelerometer", "accelerometer", "IMUAccelerometer"]:
    if name in all_devices:
        accel = all_devices[name]
        print(f"✅ Accelerometer bulundu: {name}", flush=True)
        break

if gyro:
    try:
        gyro.enable(timestep)
    except Exception as e:
        print(f"❌ Gyro enable hatası: {e}", flush=True)
        gyro = None
else:
    print("⚠️ Gyro yok (InMoov'da normal).", flush=True)

if accel:
    try:
        accel.enable(timestep)
    except Exception as e:
        print(f"❌ Accelerometer enable hatası: {e}", flush=True)
        accel = None
else:
    print("⚠️ Accelerometer yok (InMoov'da normal).", flush=True)

# ============================================================
# GPS SENSÖRÜ
# ============================================================

gps = None
for name in ["GPS", "gps", "Gps"]:
    if name in all_devices:
        gps = all_devices[name]
        print(f"✅ GPS bulundu: {name}", flush=True)
        break

if gps:
    try:
        gps.enable(timestep)
        print(f"✅ GPS enable edildi", flush=True)
    except Exception as e:
        print(f"❌ GPS enable hatası: {e}", flush=True)
        gps = None
else:
    print("⚠️ GPS yok (.wbt'ye GPS düğümü eklenmeli)", flush=True)

# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================


_clamp_warned = set()

def set_motor(name, value):
    m = motors.get(name)
    if m is None:
        return
    v = float(value)
    lo, hi = m.getMinPosition(), m.getMaxPosition()
    if hi > lo:
        c = clamp(v, lo, hi)
        if abs(c - v) > 0.05 and name not in _clamp_warned:
            _clamp_warned.add(name)
            print(f"⚠️ {name}: {v:+.2f} rad limit dışı ({lo:+.2f},{hi:+.2f}) → işaret ters olabilir", flush=True)
        v = c
    try:
        m.setPosition(v)
    except Exception as e:
        print(f"⚠️ Motor hatası {name}: {e}", flush=True)


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def op3_smoothstep(x):
    x = clamp(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def wrap_pi(a):
    return math.atan2(math.sin(a), math.cos(a))

# ============================================================
# ODA TANIMA (GPS koordinatlarına göre)
# ============================================================

ROOM_ZONES = {
    "mutfak":      {"x": (0.0, 3.0),  "z": (0.0, 4.0)},
    "salon":       {"x": (3.0, 8.0),  "z": (0.0, 5.0)},
    "yatak_odasi": {"x": (0.0, 3.0),  "z": (4.0, 8.0)},
    "banyo":       {"x": (8.0, 10.0), "z": (0.0, 3.0)},
}


def get_current_room():
    """GPS konumuna göre robotun hangi odada olduğunu döndür."""
    if gps is None:
        return "bilinmeyen"
    try:
        x, y, z = gps.getValues()
        for room, zone in ROOM_ZONES.items():
            if zone["x"][0] <= x <= zone["x"][1] and zone["z"][0] <= z <= zone["z"][1]:
                return room
        return "bilinmeyen"
    except Exception:
        return "bilinmeyen"

# ============================================================
# ODA TANIMA (GPS koordinatlarına göre)
# ============================================================

ROOM_ZONES = {
    "mutfak":      {"x": (0.0, 3.0),  "z": (0.0, 4.0)},
    "salon":       {"x": (3.0, 8.0),  "z": (0.0, 5.0)},
    "yatak_odasi": {"x": (0.0, 3.0),  "z": (4.0, 8.0)},
    "banyo":       {"x": (8.0, 10.0), "z": (0.0, 3.0)},
}


def get_current_room():
    """GPS konumuna göre robotun hangi odada olduğunu döndür."""
    if gps is None:
        return "bilinmeyen"
    try:
        x, y, z = gps.getValues()
        for room, zone in ROOM_ZONES.items():
            if zone["x"][0] <= x <= zone["x"][1] and zone["z"][0] <= z <= zone["z"][1]:
                return room
        return "bilinmeyen"
    except Exception:
        return "bilinmeyen"

# ============================================================
# INMOOV EKLEM KATMANI (yumuşak hareketli)
# ============================================================

im_limits = {}
im_target = {}
im_cur = {}

for _n, _m in im_motors.items():
    lo, hi = _m.getMinPosition(), _m.getMaxPosition()
    im_limits[_n] = (lo, hi) if hi > lo else (-1e9, 1e9)
    v = clamp(0.0, *im_limits[_n])
    im_target[_n] = v
    im_cur[_n] = v
    _m.setPosition(v)

# True iken set_arms() kol/el pozunu ezmez (jest tutulur)
gesture_active = False


def J(base):
    """Taban ad → gerçek motor adı (_link_joint ekli ya da eksiz)."""
    full = base + "_link_joint"
    return full if full in im_motors else base


def im_set(name, value):
    if name in im_motors:
        im_target[name] = clamp(float(value), *im_limits[name])


def im_flex_side(name):
    """Eklemin doğal bükülme yönü = limitin geniş olduğu taraf."""
    lo, hi = im_limits.get(name, (-1.0, 1.0))
    return 1.0 if abs(hi) >= abs(lo) else -1.0


def im_flex(name, amount):
    im_set(name, im_flex_side(name) * amount)


def im_close_frac(name, frac):
    lo, hi = im_limits.get(name, (-1e9, 1e9))
    side = im_flex_side(name)
    ext = hi if side > 0 else lo
    if abs(ext) > 1e8:
        ext = side * 1.2
    im_set(name, ext * frac)


_hand_cache = {}


def im_hand_joints(side):
    if side not in _hand_cache:
        pre = f"i01.{side}Hand."
        _hand_cache[side] = [n for n in im_motors if n.startswith(pre) and "wrist" not in n]
    return _hand_cache[side]


def im_smooth_tick():
    step = JOINT_SPEED * dt
    for n, m in im_motors.items():
        diff = im_target[n] - im_cur[n]
        if diff:
            im_cur[n] += clamp(diff, -step, step)
            m.setPosition(im_cur[n])


def hand_open():
    for side in ("left", "right"):
        for n in im_hand_joints(side):
            im_set(n, 0.0)


def hand_close():
    for side in ("left", "right"):
        for n in im_hand_joints(side):
            im_close_frac(n, FINGER_CLOSE)


def im_arm_rest(side):
    for part in ("shoulder_x", "shoulder_y", "shoulder_z", "elbow_x", "wrist_z"):
        im_set(J(f"{side}_{part}"), 0.0)


def im_arm_forward(side):
    s = IM_ARM_SIGN[side]
    im_set(J(f"{side}_shoulder_x"), 0.0)
    im_set(J(f"{side}_shoulder_z"), 0.0)
    im_set(J(f"{side}_shoulder_y"), s * SHOULDER_FWD_SIGN * 1.2)
    im_flex(J(f"{side}_elbow_x"), 0.9)


def im_arm_swing(side, fwd):
    """Yürürken kol sallama (bacak varsa)."""
    s = IM_ARM_SIGN[side]
    im_set(J(f"{side}_shoulder_x"), 0.0)
    im_set(J(f"{side}_shoulder_z"), 0.0)
    im_set(J(f"{side}_shoulder_y"), s * SHOULDER_FWD_SIGN * fwd)
    im_flex(J(f"{side}_elbow_x"), 0.2)
    im_set(J(f"{side}_wrist_z"), 0.0)


torso_cur = 0.0


def im_torso_bend(amount):
    global torso_cur
    torso_cur = amount
    im_flex(J("i01.torso.midStom"), amount)
    im_flex(J("i01.torso.topStom"), amount * 0.5)


# ============================================================
# INMOOV JEST KATMANI: EL / PARMAK / KOL / GÖVDE / KAFA  (YENİ)
# ------------------------------------------------------------
# InMoov (MyRobotLab) hareket mantığı: parmaklar (thumb, index,
# majeure, ringfinger, pinky), bilek, dirsek (elbow), omuz (shoulder
# x/y/z), gövde (topStom, midStom, lowStom) ve kafa (rothead, neck).
# Eklem adları modelde farklıysa LIST_JOINTS komutu ile listeyi gör.
# Tüm hedefler im_set() ile limitlere kırpılır → eklem zorlanmaz.
# ============================================================

gesture_running = False
gesture_name = ""
gesture_time = 0.0
gesture_event_sent = False
bow_returned = False

FINGER_ORDER = ["thumb", "index", "middle", "ring", "pinky"]

FINGER_KEYS = {
    "thumb": ("thumb",),
    "index": ("index",),
    "middle": ("majeure", "middle", "major"),
    "ring": ("ring",),
    "pinky": ("pinky", "pinkie", "little"),
}

# Parmak kapanma oranları (0 = açık, 1 = tam kapalı)
SHAPES = {
    "open":      {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0},
    "fist":      {"thumb": 1.0, "index": 1.0, "middle": 1.0, "ring": 1.0, "pinky": 1.0},
    "point":     {"thumb": 1.0, "index": 0.0, "middle": 1.0, "ring": 1.0, "pinky": 1.0},
    "peace":     {"thumb": 1.0, "index": 0.0, "middle": 0.0, "ring": 1.0, "pinky": 1.0},
    "thumbs_up": {"thumb": 0.0, "index": 1.0, "middle": 1.0, "ring": 1.0, "pinky": 1.0},
    "ok":        {"thumb": 0.6, "index": 0.6, "middle": 0.0, "ring": 0.0, "pinky": 0.0},
    "rock":      {"thumb": 1.0, "index": 0.0, "middle": 1.0, "ring": 1.0, "pinky": 0.0},
}

_head_warned = False


def find_joint(include, exclude=()):
    """İsminde include'lardan biri geçen, exclude'lardan hiçbiri geçmeyen ilk InMoov eklemi."""
    for n in im_motors:
        low = n.lower()
        if any(k in low for k in include) and not any(k in low for k in exclude):
            return n
    return None


def _sides(side):
    return ("left", "right") if side == "both" else (side,)


def finger_joints(side, finger):
    keys = FINGER_KEYS.get(finger, ())
    out = []
    for n in im_hand_joints(side):
        short = n.lower().split(".")[-1]
        if any(k in short for k in keys):
            out.append(n)
    return out


def hand_shape(side, shape):
    """side: 'left' | 'right' | 'both'. shape: {parmak: kapanma_oranı}."""
    for sd in _sides(side):
        matched = False
        for finger, frac in shape.items():
            for n in finger_joints(sd, finger):
                matched = True
                im_close_frac(n, frac * FINGER_CLOSE)
        if not matched and im_hand_joints(sd) and shape:
            # Parmak adları tanınmadıysa tüm el ortalama oranla hareket eder
            mean = sum(shape.values()) / len(shape)
            for n in im_hand_joints(sd):
                im_close_frac(n, mean * FINGER_CLOSE)


def im_arm_pose(side, sy=0.0, sx=0.0, sz=0.0, elbow=0.0, wrist=0.0):
    """sy: omuz öne/yukarı, sx: omuz yana, sz: omuz dönme, elbow: dirsek bükme."""
    s = IM_ARM_SIGN[side]
    im_set(J(f"{side}_shoulder_y"), s * SHOULDER_FWD_SIGN * sy)
    im_set(J(f"{side}_shoulder_x"), s * SHOULDER_SIDE_SIGN[side] * sx)
    im_set(J(f"{side}_shoulder_z"), s * sz)
    im_flex(J(f"{side}_elbow_x"), elbow)
    im_set(J(f"{side}_wrist_z"), wrist)


def torso_lateral(v):
    im_set(find_joint(("lowstom",)), TORSO_SIDE_SIGN * v)


def torso_twist(v):
    im_set(find_joint(("topstom",)), TORSO_TWIST_SIGN * v)


def head_set(yaw=None, pitch=None):
    global _head_warned
    yaw_j = find_joint(("rothead", "head_yaw", "headyaw"))
    pitch_j = find_joint(("neck",), exclude=("roll",))

    if yaw_j is None and pitch_j is None and not _head_warned:
        _head_warned = True
        print("⚠️ InMoov kafa eklemi bulunamadı (rothead / neck). LIST_JOINTS ile adları kontrol et.", flush=True)

    if yaw is not None and yaw_j:
        im_set(yaw_j, HEAD_YAW_SIGN * yaw)
    if pitch is not None and pitch_j:
        im_set(pitch_j, HEAD_PITCH_SIGN * pitch)


def _arg_float(arg, default):
    try:
        return float(arg)
    except (TypeError, ValueError):
        return default


# ---- Jest fonksiyonları: True döndürürse kol/el pozu tutulur ----

def g_hands_up(arg):
    for sd in ("left", "right"):
        im_arm_pose(sd, sy=2.6, elbow=0.2)
    hand_shape("both", SHAPES["open"])
    return True

def g_call_911(arg):
    """Acil durum: panik ifadesi, kollar öne, baş hızlı sallanır."""
    head_set(yaw=0.0, pitch=0.0)
    im_arm_pose("left", sy=0.5, elbow=1.0, sx=0.2)
    im_arm_pose("right", sy=0.5, elbow=1.0, sx=0.2)
    hand_shape("left", SHAPES["open"])
    hand_shape("right", SHAPES["open"])
    return True

def g_come_here(arg):
    """Buraya gel: etrafa bak, sağ eli kaldır, parmakla gel işareti yap."""
    # Başlangıç: baş düz
    head_set(yaw=0.0, pitch=0.0)
    # Sağ kol dinlensin
    im_arm_rest("right")
    im_arm_rest("left")
    return True

def g_cry(arg):
    """Ağlama: baş öne eğik, çene açık, üzgün ifade."""
    # Baş öne eğik (üzgün)
    head_set(yaw=0.0, pitch=-0.3)
    # Çene hafif açık (ağlıyor gibi)
    jaw = find_joint(("jaw", "mouth", "cene"))
    if jaw:
        im_set(jaw, 0.1)
    # Kollar aşağı, eller açık (çaresiz)
    for sd in ("left", "right"):
        im_arm_rest(sd)
    hand_shape("both", SHAPES["open"])
    return True

def g_iam_ok(arg):
    """İyiyim: rahatla, kollar aşağı, baş düz."""
    for sd in ("left", "right"):
        im_arm_rest(sd)
    head_set(yaw=0.0, pitch=0.0)
    return True

def g_arms_open(arg):
    for sd in ("left", "right"):
        im_arm_pose(sd, sy=0.0, sx=1.4)
    hand_shape("both", SHAPES["open"])
    return True


def g_arms_forward(arg):
    for sd in ("left", "right"):
        im_arm_forward(sd)
    hand_shape("both", SHAPES["open"])
    return True


def g_arms_down(arg):
    for sd in ("left", "right"):
        im_arm_rest(sd)
    hand_shape("both", SHAPES["open"])
    return True


def g_salute(arg):
    im_arm_rest("left")
    im_arm_pose("right", sy=0.3, sx=1.0, elbow=1.9)
    hand_shape("right", SHAPES["open"])
    return True


def g_point(arg):
    im_arm_rest("left")
    im_arm_pose("right", sy=1.4, elbow=0.2)
    hand_shape("right", SHAPES["point"])
    return True


def g_thumbs_up(arg):
    im_arm_rest("left")
    im_arm_pose("right", sy=1.0, elbow=1.3)
    hand_shape("right", SHAPES["thumbs_up"])
    return True


def g_peace(arg):
    im_arm_rest("left")
    im_arm_pose("right", sy=1.2, elbow=1.5)
    hand_shape("right", SHAPES["peace"])
    return True


def g_ok_sign(arg):
    im_arm_rest("left")
    im_arm_pose("right", sy=1.2, elbow=1.5)
    hand_shape("right", SHAPES["ok"])
    return True


def g_rock(arg):
    im_arm_rest("left")
    im_arm_pose("right", sy=1.3, elbow=1.4)
    hand_shape("right", SHAPES["rock"])
    return True


def g_fist(arg):
    hand_shape("both", SHAPES["fist"])
    return True


def g_hand_open(arg):
    hand_shape("both", SHAPES["open"])
    return True


def g_count(arg):
    """COUNT:n → 1-10 arası parmakla sayı göster.
    1-5: sağ el, 6-10: sol el + sağ el."""
    n = int(clamp(_arg_float(arg, 1.0), 0, 10))

    if n <= 5:
        # 1-5: sadece sağ el
        order = ["index", "middle", "ring", "pinky", "thumb"]
        shape = dict(SHAPES["fist"])
        for f in order[:n]:
            shape[f] = 0.0
        im_arm_rest("left")
        hand_shape("left", SHAPES["open"])
        im_arm_pose("right", sy=1.3, elbow=1.4)
        hand_shape("right", shape)
    else:
        # 6-10: sol el 5, sağ el (n-5)
        right_n = n - 5
        order = ["index", "middle", "ring", "pinky", "thumb"]
        right_shape = dict(SHAPES["fist"])
        for f in order[:right_n]:
            right_shape[f] = 0.0

        # Sol el tamamen açık (5 parmak)
        im_arm_pose("left", sy=1.3, elbow=1.4)
        hand_shape("left", SHAPES["open"])

        # Sağ el (n-5) parmak
        im_arm_pose("right", sy=1.3, elbow=1.4)
        hand_shape("right", right_shape)

    return True

def g_finger_wave(arg):
    # Hareket gesture_tick() içinde animasyonla yapılır; kollar olduğu gibi kalır
    return True


def g_bow(arg):
    im_torso_bend(0.7)
    return False


def g_torso_left(arg):
    torso_lateral(0.35)
    return False


def g_torso_right(arg):
    torso_lateral(-0.35)
    return False


def g_torso_bend(arg):
    im_torso_bend(clamp(_arg_float(arg, 0.4), 0.0, 1.0))
    return False


def g_twist_left(arg):
    torso_twist(0.5)
    return False


def g_twist_right(arg):
    torso_twist(-0.5)
    return False


def g_torso_center(arg):
    im_torso_bend(0.0)
    torso_lateral(0.0)
    torso_twist(0.0)
    return False


def g_look_left(arg):
    head_set(yaw=math.radians(_arg_float(arg, 35.0)))
    return False


def g_look_right(arg):
    head_set(yaw=-math.radians(_arg_float(arg, 35.0)))
    return False


def g_look_up(arg):
    head_set(pitch=math.radians(_arg_float(arg, 20.0)))
    return False


def g_look_down(arg):
    head_set(pitch=-math.radians(_arg_float(arg, 20.0)))
    return False


def g_look_center(arg):
    head_set(yaw=0.0, pitch=0.0)
    return False


# ============================================================
# YENİ JESTLER: BAŞ / GÖZ / ÇENE / BİLEK / ANİMASYON
# ============================================================

def g_nod_yes(arg):
    """Evet: baş öne-arkaya sallanır (neck pitch)"""
    return True             # animasyon gesture_tick içinde yapılır


def g_shake_no(arg):
    """Hayır: baş sağa-sola sallanır (rothead yaw)"""
    return True             # animasyon gesture_tick içinde yapılır


def g_eyes_look(arg):
    """Göz yönü: EYES:left/right/up/down/center/ul/ur/dl/dr/cross/revcross"""
    # Modeldeki gerçek eklem isimlerini bul
    # eyeLeft_link / eyeRight_link → muhtemelen UD (yukarı-aşağı)
    # eyeLeft.001_link / eyeRight.001_link → muhtemelen LR (sol-sağ)
    l_ud = find_joint(("eyeleft_link", "eyeleftud"))
    l_lr = find_joint(("eyeleft.001", "eyeleftlr"))
    r_ud = find_joint(("eyeright_link", "eyerightud"))
    r_lr = find_joint(("eyeright.001", "eyerightlr"))

    a = (arg or "").strip().lower()

    def set_eye(ud_joint, lr_joint, ud_val, lr_val):
        if ud_joint:
            im_set(ud_joint, ud_val)   # UD ekseni: + yukarı, - aşağı
        if lr_joint:
            im_set(lr_joint, lr_val)   # LR ekseni: + sol, - sağ (deneyerek ayarla)

    if a == "center":
        set_eye(l_ud, l_lr, 0.0, 0.0)
        set_eye(r_ud, r_lr, 0.0, 0.0)
    elif a == "up":
        set_eye(l_ud, l_lr, 0.7, 0.0)
        set_eye(r_ud, r_lr, 0.7, 0.0)
    elif a == "down":
        set_eye(l_ud, l_lr, -0.7, 0.0)
        set_eye(r_ud, r_lr, -0.7, 0.0)
    elif a == "left":
        set_eye(l_ud, l_lr, 0.0, 0.3)
        set_eye(r_ud, r_lr, 0.0, 0.3)
    elif a == "right":
        set_eye(l_ud, l_lr, 0.0, -0.3)
        set_eye(r_ud, r_lr, 0.0, -0.3)
    elif a == "ul":   # yukarı-sol
        set_eye(l_ud, l_lr, 0.7, 0.3)
        set_eye(r_ud, r_lr, 0.7, 0.3)
    elif a == "ur":   # yukarı-sağ
        set_eye(l_ud, l_lr, 0.7, -0.3)
        set_eye(r_ud, r_lr, 0.7, -0.3)
    elif a == "dl":   # aşağı-sol
        set_eye(l_ud, l_lr, -0.7, 0.3)
        set_eye(r_ud, r_lr, -0.7, 0.3)
    elif a == "dr":   # aşağı-sağ
        set_eye(l_ud, l_lr, -0.7, -0.3)
        set_eye(r_ud, r_lr, -0.7, -0.3)
    elif a == "cross":      # şaşı bak (sol göz içe, sağ göz içe)
        set_eye(l_ud, l_lr, 0.0, -0.3)
        set_eye(r_ud, r_lr, 0.0, 0.3)
    elif a == "revcross":   # ters şaşı
        set_eye(l_ud, l_lr, 0.0, 0.3)
        set_eye(r_ud, r_lr, 0.0, -0.3)
    return False

def g_jaw_open(arg):
    """Çene açma: JAW:<0-1>"""
    jaw = find_joint(("jaw", "mouth", "cene"))   # çene eklemini bul
    if jaw:
        im_set(jaw, clamp(_arg_float(arg, 0.3), 0.0, 0.6))  # çeneyi aç
    return False

def g_shake_hand(arg):
    """El sıkışma: sağ el uzatılır, kavranır, sallanır, bırakılır."""
    # Baş hafif öne eğik (karşıdakine bakıyor)
    head_set(yaw=0.0, pitch=-0.1)
    # Sağ kol öne uzatılmış (el sıkma pozisyonu)
    im_arm_pose("right", sy=1.5, elbow=0.8, sx=0.3)
    # Sol kol dinlensin
    im_arm_rest("left")
    # Sağ el açık (el sıkma için hazır)
    hand_shape("right", SHAPES["open"])
    # Sol el açık
    hand_shape("left", SHAPES["open"])
    return True

def g_juggle(arg):
    """Jonglörlük: 7 kez top atıp yakalama hareketi."""
    # Başlangıç: baş hafif öne eğik (topa bakıyor)
    head_set(yaw=0.0, pitch=-0.1)
    # Her iki kol da hazır (dirsek bükük)
    im_arm_pose("left", sy=0.6, elbow=1.0, sx=0.2)
    im_arm_pose("right", sy=0.6, elbow=1.0, sx=0.2)
    # Eller yarı açık (top tutar gibi)
    hand_shape("left", SHAPES["fist"])
    hand_shape("right", SHAPES["fist"])
    return True

def g_juggle2(arg):
    """Jonglörlük 2: daha uzun, 10+ atış, çeşitli kol pozisyonları."""
    # Başlangıç: baş hafif öne eğik (topa bakıyor)
    head_set(yaw=0.0, pitch=-0.1)
    # Her iki kol da hazır
    im_arm_pose("left", sy=0.6, elbow=1.0, sx=0.2)
    im_arm_pose("right", sy=0.6, elbow=1.0, sx=0.2)
    hand_shape("left", SHAPES["fist"])
    hand_shape("right", SHAPES["fist"])
    return True

def g_wrist_rotate(arg):
    """Bilek döndürme: WRIST_ROTATE:left / WRIST_ROTATE:right / WRIST_ROTATE:both"""
    side = arg if arg in ("left", "right") else "both"
    for sd in _sides(side):
        w = find_joint((f"{sd}hand.wrist", f"{sd}_wrist"))  # bilek eklemini bul
        if w:
            im_set(w, 0.8)          # bileği döndür
    return True

def g_about(arg):
    """Kendini tanıtma: kollar hafif oynar, baş sağa sola döner."""
    # Başlangıç pozu: kollar hafif öne, dirsek bükük
    for sd in ("left", "right"):
        im_arm_pose(sd, sy=0.8, elbow=1.2, sx=0.2)
    hand_shape("both", SHAPES["open"])
    # Baş hafif sağa
    head_set(yaw=0.3, pitch=0.1)
    return True

def g_arm_left_side(arg):
    """Sol kolu yana uzat + baş sola dön."""
    # Baş sola
    head_set(yaw=0.5, pitch=0.0)
    # Sol kol yana uzat (sy: omuz öne, sx: omuz yana, elbow: dirsek)
    im_arm_pose("left", sy=0.0, sx=1.2, elbow=0.2)
    # Sağ kol dinlensin
    im_arm_rest("right")
    hand_shape("left", SHAPES["open"])
    hand_shape("right", SHAPES["fist"])
    return True


def g_arm_right_side(arg):
    """Sağ kolu yana uzat + baş sağa dön."""
    # Baş sağa
    head_set(yaw=-0.5, pitch=0.0)
    # Sağ kol yana uzat
    im_arm_pose("right", sy=0.0, sx=1.2, elbow=0.2)
    # Sol kol dinlensin
    im_arm_rest("left")
    hand_shape("right", SHAPES["open"])
    hand_shape("left", SHAPES["fist"])
    return True

def g_battery_level(arg):
    """Batarya seviyesini gösterir gibi yapar: elini kaldırır, başını sallar."""
    # Sağ eli kaldır (sanki bir şey gösteriyor)
    im_arm_pose("right", sy=1.5, elbow=1.0, sx=0.3)
    hand_shape("right", SHAPES["point"])  # işaret parmağı havada
    # Sol kol dinlensin
    im_arm_rest("left")
    # Baş hafif yukarı (onaylama)
    head_set(yaw=0.0, pitch=0.15)
    return True

def g_boxing(arg):
    """Boks: dönüşümlü yumruk (gesture_tick içinde animasyon)"""
    return True


def g_dance(arg):
    """Dans: gövde + kol sallama (gesture_tick içinde animasyon)"""
    return True

GESTURES = {
    # Kol + el
    "HANDS_UP": g_hands_up,
    "ARMS_UP": g_hands_up,
    "ARMS_OPEN": g_arms_open,
    "ARMS_FORWARD": g_arms_forward,
    "ARMS_DOWN": g_arms_down,
    "REST": g_arms_down,
    "SALUTE": g_salute,
    "POINT": g_point,
    "THUMBS_UP": g_thumbs_up,
    "PEACE": g_peace,
    "OK_SIGN": g_ok_sign,
    "ROCK": g_rock,
    "COUNT": g_count,
    # Sadece el / parmak
    "FIST": g_fist,
    "HAND_CLOSE": g_fist,
    "HAND_OPEN": g_hand_open,
    "FINGER_WAVE": g_finger_wave,
    # Gövde
    "BOW": g_bow,
    "TORSO_LEFT": g_torso_left,
    "TORSO_RIGHT": g_torso_right,
    "TORSO_BEND": g_torso_bend,
    "TWIST_LEFT": g_twist_left,
    "TWIST_RIGHT": g_twist_right,
    "TORSO_CENTER": g_torso_center,
    # Kafa
    "LOOK_LEFT": g_look_left,
    "LOOK_RIGHT": g_look_right,
    "LOOK_UP": g_look_up,
    "LOOK_DOWN": g_look_down,
    "LOOK_CENTER": g_look_center,
    "CALL_911": g_call_911,
    "I_AM_OK": g_iam_ok,
    # YENİ jestler
    "NOD_YES": g_nod_yes,  # baş evet sallama
    "SHAKE_NO": g_shake_no,  # baş hayır sallama
    "EYES": g_eyes_look,  # göz yönü
    "JAW": g_jaw_open,  # çene açma
    "WRIST_ROTATE": g_wrist_rotate,  # bilek döndürme
    "BOXING": g_boxing,  # boks animasyonu
    "DANCE": g_dance,  # dans animasyonu
    "ABOUT": g_about,    "ARM_LEFT_SIDE": g_arm_left_side,
    "ARM_RIGHT_SIDE": g_arm_right_side,
    "BATTERY_LEVEL": g_battery_level,
    "COME_HERE": g_come_here,
    "CRY": g_cry,
    "JUGGLE": g_juggle,
    "JUGGLE2": g_juggle2,
    "SHAKE_HAND": g_shake_hand,
}

GESTURE_DURATIONS = {
    "FINGER_WAVE": 4.0,
    "BOW": BOW_HOLD + 1.5,
    "NOD_YES": NOD_TIME,  # baş evet sallama süresi
    "SHAKE_NO": SHAKE_TIME,  # baş hayır sallama süresi
    "BOXING": BOX_TIME,  # boks süresi
    "DANCE": DANCE_TIME,  # dans süresi
    "ABOUT": 40.0,  # 6 saniye sürsün
    "ARM_LEFT_SIDE": 5.0,  # 5 saniye (MRL'deki sleep(5) ile aynı)
    "ARM_RIGHT_SIDE": 5.0,
    "BATTERY_LEVEL": 9.0,  # 4 saniye (sesli okuma süresine yakın)
    "CALL_911": 6.0,
    "I_AM_OK": 3.0,
    "COME_HERE": 20.0,  # 20 saniye (MRL'deki toplam süreye yakın)
    "CRY": 5.0,  # 5 saniye ağlama
    "JUGGLE": 12.0,  # 12 saniye (7 atış x ~1.7 saniye)
    "JUGGLE2": 20.0,  # 20 saniye (daha uzun)
    "SHAKE_HAND": 8.0,  # 8 saniye el sıkışma



}


# Socket'te aynı komut tekrar gelse bile yeniden çalışması gereken komutlar
GESTURE_CMDS = set(GESTURES) | {"LIST_JOINTS", "JOINT", "FINGER", "ROLL_SWEEP", "AUTOTUNE"}


def start_gesture(base, arg):
    global gesture_active, gesture_running, gesture_name, gesture_time
    global gesture_event_sent, bow_returned, carrying

    gesture_name = base
    gesture_time = 0.0
    gesture_event_sent = False
    bow_returned = False
    gesture_running = True

    claims = GESTURES[base](arg)
    if claims:
        carrying = False
    gesture_active = bool(claims)


def gesture_tick():
    global gesture_running, gesture_time, gesture_event_sent, bow_returned

    gesture_time += dt

    if gesture_name == "FINGER_WAVE":
        for sd in ("left", "right"):
            for i, f in enumerate(FINGER_ORDER):
                ph = 2.0 * math.pi * FINGER_WAVE_FREQ * gesture_time - i * 0.8
                frac = 0.5 + 0.5 * math.sin(ph)
                for n in finger_joints(sd, f):
                    im_close_frac(n, frac * FINGER_CLOSE)

    if gesture_name == "BOW" and not bow_returned and gesture_time >= BOW_HOLD:
        bow_returned = True
        im_torso_bend(0.0)

        if gesture_name == "ABOUT":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)

        if gesture_name in ("ARM_LEFT_SIDE", "ARM_RIGHT_SIDE"):
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)

        if gesture_name == "CALL_911":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)

        if gesture_name == "COME_HERE":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)

        if gesture_name == "I_AM_OK":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)

        if gesture_name == "BATTERY_LEVEL":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)

        if gesture_name == "JUGGLE":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)
            hand_shape("both", SHAPES["open"])

        if gesture_name == "SHAKE_HAND":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)
            hand_shape("both", SHAPES["open"])

        if gesture_name == "JUGGLE2":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)
            hand_shape("both", SHAPES["open"])

        if gesture_name == "CRY":
            for sd in ("left", "right"):
                im_arm_rest(sd)
            head_set(yaw=0.0, pitch=0.0)
            jaw = find_joint(("jaw", "mouth", "cene"))
            if jaw:
                im_set(jaw, 0.0)

    # ---- YENİ: CRY (ağlama) animasyonu ----
    if gesture_name == "CRY":
        t = gesture_time
        # Baş hafifçe sallanır (hıçkırık)
        head_set(
            yaw=0.0,
            pitch=-0.3 + 0.05 * math.sin(2 * math.pi * 2.0 * t)
        )
        # Çene hafif açılıp kapanır (ağlama)
        jaw = find_joint(("jaw", "mouth", "cene"))
        if jaw:
            im_set(jaw, 0.1 + 0.05 * math.sin(2 * math.pi * 3.0 * t))
        # Kollar aşağı, eller açık
        for sd in ("left", "right"):
            im_arm_rest(sd)
        hand_shape("both", SHAPES["open"])

    # ---- YENİ: SHAKE_HAND (el sıkışma) animasyonu ----
    if gesture_name == "SHAKE_HAND":
        t = gesture_time

        # Faz 1 (0-2 sn): el uzat
        if t < 2.0:
            u = clamp(t / 2.0, 0.0, 1.0)
            k = op3_smoothstep(u)
            head_set(yaw=0.0, pitch=-0.1)
            im_arm_pose("right", sy=0.5 + 1.0 * k, elbow=1.0 - 0.2 * k, sx=0.3)
            im_arm_rest("left")
            hand_shape("right", SHAPES["open"])
            hand_shape("left", SHAPES["open"])

        # Faz 2 (2-4 sn): el sık (kavra)
        elif t < 4.0:
            u = (t - 2.0) / 2.0
            head_set(yaw=0.0, pitch=-0.1)
            im_arm_pose("right", sy=1.5, elbow=0.8, sx=0.3)
            im_arm_rest("left")
            hand_shape("right", SHAPES["fist"])
            hand_shape("left", SHAPES["open"])

        # Faz 3 (4-6 sn): salla (yukarı-aşağı)
        elif t < 6.0:
            u = (t - 4.0) / 2.0
            # Sallama hareketi
            sway = 0.1 * math.sin(2 * math.pi * 2.0 * u)
            head_set(yaw=0.0, pitch=-0.1 + sway)
            im_arm_pose("right", sy=1.5 + sway, elbow=0.8, sx=0.3)
            im_arm_rest("left")
            hand_shape("right", SHAPES["fist"])
            hand_shape("left", SHAPES["open"])

        # Faz 4 (6-8 sn): bırak, eli indir
        else:
            u = (t - 6.0) / 2.0
            k = op3_smoothstep(u)
            head_set(yaw=0.0, pitch=-0.1)
            im_arm_pose("right", sy=1.5 - 1.5 * k, elbow=0.8, sx=0.3)
            im_arm_rest("left")
            hand_shape("right", SHAPES["open"])
            hand_shape("left", SHAPES["open"])

    # ---- YENİ: JUGGLE (jonglörlük) animasyonu ----
    if gesture_name == "JUGGLE":
        t = gesture_time

        # 7 atış döngüsü, her biri ~1.7 saniye
        cycle = int(t / 1.7) % 7
        t_local = (t % 1.7) / 1.7  # 0-1 arası

        # Sağdan sola atış (çift indeksler)
        if cycle % 2 == 0:
            # Faz 1: sağ el yukarı, sol el aşağı
            if t_local < 0.5:
                u = t_local / 0.5
                k = op3_smoothstep(u)
                im_arm_pose("right", sy=0.6 + 0.8 * k, elbow=1.0, sx=0.2)
                im_arm_pose("left", sy=0.6 - 0.3 * k, elbow=1.0, sx=0.2)
                hand_shape("right", SHAPES["open"])  # top bırakıldı
                hand_shape("left", SHAPES["fist"])   # top yakalanacak
            # Faz 2: sol el yukarı, sağ el aşağı
            else:
                u = (t_local - 0.5) / 0.5
                k = op3_smoothstep(u)
                im_arm_pose("right", sy=1.4 - 0.8 * k, elbow=1.0, sx=0.2)
                im_arm_pose("left", sy=0.3 + 0.8 * k, elbow=1.0, sx=0.2)
                hand_shape("right", SHAPES["fist"])
                hand_shape("left", SHAPES["open"])

        # Soldan sağa atış (tek indeksler)
        else:
            # Faz 1: sol el yukarı, sağ el aşağı
            if t_local < 0.5:
                u = t_local / 0.5
                k = op3_smoothstep(u)
                im_arm_pose("left", sy=0.6 + 0.8 * k, elbow=1.0, sx=0.2)
                im_arm_pose("right", sy=0.6 - 0.3 * k, elbow=1.0, sx=0.2)
                hand_shape("left", SHAPES["open"])
                hand_shape("right", SHAPES["fist"])
            # Faz 2: sağ el yukarı, sol el aşağı
            else:
                u = (t_local - 0.5) / 0.5
                k = op3_smoothstep(u)
                im_arm_pose("left", sy=1.4 - 0.8 * k, elbow=1.0, sx=0.2)
                im_arm_pose("right", sy=0.3 + 0.8 * k, elbow=1.0, sx=0.2)
                hand_shape("left", SHAPES["fist"])
                hand_shape("right", SHAPES["open"])

        # Baş hafifçe sallanır (topu takip ediyor)
        head_set(
            yaw=0.15 * math.sin(2 * math.pi * 0.5 * t),
            pitch=-0.1
        )

    # ---- YENİ: JUGGLE2 (jonglörlük 2) animasyonu ----
    if gesture_name == "JUGGLE2":
        t = gesture_time

        # 10 atış döngüsü, her biri ~2 saniye
        cycle = int(t / 2.0) % 10
        t_local = (t % 2.0) / 2.0  # 0-1 arası

        # Çift indeksler: sağdan sola, tek indeksler: soldan sağa
        if cycle % 2 == 0:
            # Sağdan sola atış
            if t_local < 0.5:
                u = t_local / 0.5
                k = op3_smoothstep(u)
                # Sağ kol yukarı, sol kol aşağı
                im_arm_pose("right", sy=0.6 + 1.0 * k, elbow=1.0, sx=0.2)
                im_arm_pose("left", sy=0.6 - 0.4 * k, elbow=1.0, sx=0.2)
                hand_shape("right", SHAPES["open"])
                hand_shape("left", SHAPES["fist"])
            else:
                u = (t_local - 0.5) / 0.5
                k = op3_smoothstep(u)
                # Sol kol yukarı, sağ kol aşağı
                im_arm_pose("right", sy=1.6 - 1.0 * k, elbow=1.0, sx=0.2)
                im_arm_pose("left", sy=0.2 + 1.0 * k, elbow=1.0, sx=0.2)
                hand_shape("right", SHAPES["fist"])
                hand_shape("left", SHAPES["open"])
        else:
            # Soldan sağa atış
            if t_local < 0.5:
                u = t_local / 0.5
                k = op3_smoothstep(u)
                # Sol kol yukarı, sağ kol aşağı
                im_arm_pose("left", sy=0.6 + 1.0 * k, elbow=1.0, sx=0.2)
                im_arm_pose("right", sy=0.6 - 0.4 * k, elbow=1.0, sx=0.2)
                hand_shape("left", SHAPES["open"])
                hand_shape("right", SHAPES["fist"])
            else:
                u = (t_local - 0.5) / 0.5
                k = op3_smoothstep(u)
                # Sağ kol yukarı, sol kol aşağı
                im_arm_pose("left", sy=1.6 - 1.0 * k, elbow=1.0, sx=0.2)
                im_arm_pose("right", sy=0.2 + 1.0 * k, elbow=1.0, sx=0.2)
                hand_shape("left", SHAPES["fist"])
                hand_shape("right", SHAPES["open"])

        # Baş hafifçe sallanır (topu takip ediyor)
        head_set(
            yaw=0.2 * math.sin(2 * math.pi * 0.4 * t),
            pitch=-0.1 + 0.05 * math.sin(2 * math.pi * 0.6 * t)
        )


    # ---- YENİ: CALL_911 (acil durum) animasyonu ----
    if gesture_name == "CALL_911":
        t = gesture_time
        head_set(
            yaw=0.6 * math.sin(2 * math.pi * 2.0 * t),
            pitch=0.1 * math.sin(2 * math.pi * 3.0 * t)
        )
        for sd in ("left", "right"):
            im_arm_pose(
                sd,
                sy=0.5 + 0.1 * math.sin(2 * math.pi * 4.0 * t),
                elbow=1.0,
                sx=0.2
            )
        hand_shape("left", SHAPES["open"])
        hand_shape("right", SHAPES["open"])

    # ---- YENİ: COME_HERE (buraya gel) animasyonu ----
    if gesture_name == "COME_HERE":
        t = gesture_time

        # Faz 1 (0-6 sn): etrafa bak (sağa-sola)
        if t < 6.0:
            phase = int(t / 3.0) % 2
            if phase == 0:
                head_set(yaw=-0.4, pitch=0.0)  # sağa bak
            else:
                head_set(yaw=0.4, pitch=0.0)   # sola bak
            for sd in ("left", "right"):
                im_arm_rest(sd)

        # Faz 2 (6-10.5 sn): sağ eli kaldır, işaret parmağı
        elif t < 10.5:
            head_set(yaw=0.0, pitch=0.0)
            im_arm_pose("right", sy=1.5, elbow=0.5, sx=0.3)
            hand_shape("right", SHAPES["point"])
            im_arm_rest("left")

        # Faz 3 (10.5-16 sn): parmağı "gel" anlamında kıvır
        elif t < 16.0:
            head_set(yaw=0.0, pitch=0.0)
            im_arm_pose("right", sy=1.5, elbow=0.5, sx=0.3)
            # Parmak kıvırma animasyonu (index parmağı)
            u = (t - 10.5) / 5.5  # 0-1 arası
            finger_frac = 0.5 + 0.5 * math.sin(2 * math.pi * 2.0 * u)
            # Sadece index parmağını kıvır
            index_joints = finger_joints("right", "index")
            for n in index_joints:
                im_close_frac(n, finger_frac * FINGER_CLOSE)
            # Diğer parmaklar açık
            for f in ["thumb", "middle", "ring", "pinky"]:
                for n in finger_joints("right", f):
                    im_close_frac(n, 0.0)
            im_arm_rest("left")

        # Faz 4 (16-20 sn): baş salla, eli indir
        else:
            u = (t - 16.0) / 4.0  # 0-1 arası
            k = op3_smoothstep(u)
            # Baş sallama (gel işareti)
            head_set(yaw=0.3 * math.sin(2 * math.pi * 1.5 * u), pitch=0.0)
            # Kolu indir
            im_arm_pose("right", sy=1.5 - 1.5 * k, elbow=0.5, sx=0.3)
            hand_shape("right", SHAPES["open"])
            im_arm_rest("left")

    # ---- YENİ: Baş evet sallama animasyonu ----
    if gesture_name == "NOD_YES":
        neck_j = find_joint(("neck",), exclude=("roll",))   # boyun eklemini bul
        if neck_j:
            im_set(neck_j, NOD_AMP * math.sin(2 * math.pi * 1.5 * gesture_time))  # sinüs ile salla

    # ---- YENİ: Baş hayır sallama animasyonu ----
    if gesture_name == "SHAKE_NO":
        rothead_j = find_joint(("rothead", "head_yaw", "headyaw"))  # baş döndürme eklemini bul
        if rothead_j:
            im_set(rothead_j, SHAKE_AMP * math.sin(2 * math.pi * 1.2 * gesture_time))  # sinüs ile salla

    # ---- YENİ: Boks animasyonu ----
    if gesture_name == "BOXING":
        phase = math.sin(2 * math.pi * 2.0 * gesture_time)  # salınım fazı
        im_arm_pose("left", sy=1.5 + 0.8 * phase, elbow=1.2)   # sol kol ileri-geri
        im_arm_pose("right", sy=1.5 - 0.8 * phase, elbow=1.2)  # sağ kol ters yönde
        hand_shape("both", SHAPES["fist"])                     # iki el yumruk

    # ---- YENİ: ABOUT (kendini tanıtma) animasyonu ----
    if gesture_name == "ABOUT":
        # 9 farklı poz, her biri ~2 saniye (toplam 20 saniye)
        phase = int(gesture_time / 2.0) % 9  # 0-8 arası poz indeksi
        t_local = (gesture_time % 2.0) / 2.0  # 0-1 arası yerel ilerleme

        # Her poz için farklı kol/baş açıları
        # (sol_sy, sol_elbow, sağ_sy, sağ_elbow, head_yaw, head_pitch)
        poses = [
            (0.8, 1.2, 0.8, 1.2, 0.3, 0.1),  # poz 0: hafif öne
            (0.5, 1.5, 0.7, 1.0, 0.5, 0.0),  # poz 1: sol kol daha yukarı
            (0.7, 1.0, 0.5, 1.5, 0.2, 0.1),  # poz 2: sağ kol daha yukarı
            (0.6, 1.3, 0.6, 1.3, 0.4, -0.1),  # poz 3: baş sağa
            (0.9, 0.8, 0.9, 0.8, 0.0, 0.2),  # poz 4: kollar açık, baş yukarı
            (0.4, 1.6, 0.4, 1.6, -0.3, 0.0),  # poz 5: kollar yukarı, baş sol
            (0.7, 1.2, 0.9, 0.9, 0.2, 0.1),  # poz 6: sağ kol açık
            (0.9, 0.9, 0.7, 1.2, -0.2, 0.1),  # poz 7: sol kol açık
            (0.5, 1.4, 0.5, 1.4, 0.0, 0.0),  # poz 8: kollar yukarı, baş düz
        ]

        sy_l, el_l, sy_r, el_r, hy, hp = poses[phase]

        # Yumuşak geçiş için smoothstep
        k = op3_smoothstep(t_local)

        im_arm_pose("left", sy=sy_l, elbow=el_l, sx=0.2)
        im_arm_pose("right", sy=sy_r, elbow=el_r, sx=0.2)
        head_set(yaw=hy, pitch=hp)
        hand_shape("both", SHAPES["open"])

    # ---- YENİ: Dans animasyonu ----
    if gesture_name == "DANCE":
        torso_lateral(0.3 * math.sin(2 * math.pi * 1.0 * gesture_time))  # gövde yana sallan
        for sd in ("left", "right"):
            im_arm_pose(
                sd,
                sy=1.0 + 0.5 * math.sin(2 * math.pi * 1.5 * gesture_time),  # kol yukarı-aşağı
                sx=0.8                                                       # kol yana açık
            )
        hand_shape("both", SHAPES["open"])                                  # iki el açık

    if gesture_time >= GESTURE_DURATIONS.get(gesture_name, GESTURE_TIME):
        if gesture_name == "FINGER_WAVE":
            hand_shape("both", SHAPES["open"])
        # ---- YENİ: Jest bitince eklemleri sıfırla ----
        if gesture_name in ("NOD_YES", "SHAKE_NO"):
            head_set(yaw=0.0, pitch=0.0)        # başı merkeze al
        if gesture_name == "BOXING":
            for sd in ("left", "right"):
                im_arm_rest(sd)                  # kolları dinlendir
        if gesture_name == "DANCE":
            im_torso_bend(0.0)                   # gövdeyi dik yap
            torso_lateral(0.0)                   # gövde yana eğilmeyi sıfırla
            for sd in ("left", "right"):
                im_arm_rest(sd)                  # kolları dinlendir
        gesture_running = False
        if not gesture_event_sent:
            gesture_event_sent = True
            print(f"🖐️ Jest tamamlandı: {gesture_name} → GESTURE_DONE", flush=True)
            send_task_event("GESTURE_DONE")


def resolve_joint(name):
    """Tam ad ya da tek eşleşen parça ad → gerçek InMoov eklem adı."""
    if name in im_motors:
        return name
    cands = [n for n in im_motors if name.lower() in n.lower()]
    if len(cands) == 1:
        return cands[0]
    if not cands:
        print(f"⚠️ Eklem bulunamadı: {name} (LIST_JOINTS ile bak)", flush=True)
    else:
        print(f"⚠️ '{name}' birden fazla eklemle eşleşti: {cands[:6]}", flush=True)
    return None


def cmd_joint(arg):
    """JOINT:<eklem_adı>:<radyan>  → tek eklemi doğrudan sür."""
    try:
        name, val = arg.rsplit(":", 1)
        val = float(val)
    except ValueError:
        print("⚠️ Kullanım: JOINT:<eklem_adı>:<radyan>", flush=True)
        return
    target = resolve_joint(name.strip())
    if target:
        im_set(target, val)
        print(f"🔧 {target} → {im_target[target]:+.2f} rad", flush=True)


def cmd_finger(arg):
    """FINGER:<left|right|both>:<thumb|index|middle|ring|pinky>:<0-1>  → tek parmak."""
    parts = arg.split(":")
    if len(parts) != 3:
        print("⚠️ Kullanım: FINGER:<left|right|both>:<parmak>:<0-1>", flush=True)
        return
    side, finger, frac = parts[0].strip(), parts[1].strip(), parts[2].strip()
    if side not in ("left", "right", "both") or finger not in FINGER_KEYS:
        print("⚠️ Geçersiz el ya da parmak adı", flush=True)
        return
    frac = clamp(_arg_float(frac, 0.0), 0.0, 1.0)
    for sd in _sides(side):
        for n in finger_joints(sd, finger):
            im_close_frac(n, frac * FINGER_CLOSE)
    print(f"☝️ {side} {finger} → {frac:.2f}", flush=True)


def list_joints():
    print("📋 InMoov eklemleri:", flush=True)
    for n, (lo, hi) in im_limits.items():
        print(f"   {n:42s} min={lo:+.2f} max={hi:+.2f}", flush=True)


# ============================================================
# DENGE / DURUŞ PARAMETRELERİ (InMoov bacağı)
# ============================================================

# InMoov bacak boyları (URDF'den) - scene tree ile doğrula
L1 = 0.40               # Uyluk (m)
L2 = 0.30               # Kaval (m)
HIP_HALF_WIDTH = 0.10   # İki kalça ekleminin arasının yarısı (m) ← ÖLÇ

# Sarkaç ölçeği: büyük robot daha yavaş hareket eder
TSCALE = math.sqrt((L1 + L2) / 0.186)    # ≈ 1.94

# Diz açısından kalça yüksekliği (L1 != L2 için doğru formül)
def _hip_h(knee):
    return math.sqrt(L1 * L1 + L2 * L2 + 2.0 * L1 * L2 * math.cos(knee))

CROUCH_KNEE = 0.30
STAND_KNEE = 0.30

HIP_HEIGHT_WALK = _hip_h(CROUCH_KNEE)     # ≈ 0.68 m
HIP_HEIGHT_STAND = _hip_h(STAND_KNEE)     # ≈ 0.70 m
HIP_HEIGHT = HIP_HEIGHT_STAND

# Yürüyüş (küçük adım = daha güvenli)
WALK_PERIOD = 2.0    # 2 saniyede bir adım
DUTY = 0.70
STEP_LENGTH = 0.01  # 1 cm (çok küçük adım)
FOOT_CLEAR = 0.01    # 1 cm (ayağı çok az kaldır)
SWAY_ROLL =  0.10 * math.atan(HIP_HALF_WIDTH / HIP_HEIGHT_WALK)   # ağırlığı destek ayağına taşı
ARM_SWING = 0.30
RAMP_TIME = 2.0 * TSCALE
SETTLE_TIME = 1.0 * TSCALE
SWAY_RAMP_TIME = 1.0 * TSCALE
CROUCH_RAMP_TIME = 1.5 * TSCALE
FORWARD_SIGN = 1.0
STEP_SIGN = 1.0
ROLL_SIGN = 1.0
ARM_SIGN = 1.0

SWAY_SIGN = -1.0          # ağırlık yanlış bacağa kayıyorsa -1.0
HIP_FB_GAIN = 0.0        # kalça stratejisi (autotune bulur)

TORSO_JOINTS = {
    "i01.torso.topStom_link_joint": 0.22,   # limit ±0.26
    "Empty.002_link_joint": 0.15,           # limitsiz, 0.15 ile başla
}
TORSO_LEAN_SIGN = 1.0    # gövde destek ayağının TERSİNE yatıyorsa -1.0 yap

GAIT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gait_params.json")

TRIAL_DEBUG = True
TRIAL_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trial_log.csv")


TRIAL_TIME = 25.0        # bir denemenin süresi (sn)
FALL_UP_MIN = 0.75       # gövde dikliği bunun altına inerse "düştü"

AUTOTUNE_ON_START = False
AUTOTUNE_FOREVER = True # True: komut beklemeden, bulana kadar dener
GOOD_DIST = 0.25       # bu mesafeyi (m) düşmeden yürürse "başardı" say
GOOD_REPEATS = 3         # üst üste kaç denemede başarmalı

TRIAL_DEBUG = True
TRIAL_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trial_log.csv")

ANKLE_TRIM_L = 0.0
ANKLE_TRIM_R = 0.0

walk_time = 0.0
walk_phase = 0.0
test_ankle_offset = 0.0
test_hip_offset = 0.0

# ---- Denge (IMU geri beslemesi) ----
BALANCE_ENABLED = True

KP_ROLL = 0.3
KD_ROLL = 0.05
KP_PITCH = 0.6
KD_PITCH = 0.08
FB_LIMIT = 0.20
TILT_FILTER = 0.15

ROLL_FB_SIGN = 1.0
PITCH_FB_SIGN = 1.0

imu_ready = False
imu_ax0 = 0.0
imu_ay0 = 0.0

fb_roll = 0.0
fb_pitch = 0.0
tilt_roll_f = 0.0
tilt_pitch_f = 0.0
rate_roll_f = 0.0
rate_pitch_f = 0.0

STAND_UP_TIME = 2.0 * TSCALE
STAND_SETTLE = 1.0
STAND_CHECK_HOLD = 1.0
STAND_CHECK_MAX = 6.0
STAND_TILT_WARN = 0.05

TILT_OK = 0.05
RATE_OK = 0.25

def ankle_sweep():
    """Ayak bileği ofsetini -0.5..+0.5 tarar, işaretli öne/arkaya eğimi ölçer (geri besleme KAPALI)."""
    global HIP_HEIGHT, imu_ready, test_ankle_offset, test_hip_offset
    imu_ready = False
    pos = list(trans_field.getSFVec3f())
    pos[2] += 0.03
    rot = [0.0, 0.0, 1.0, 0.0]

    def reset():
        trans_field.setSFVec3f(pos)
        rot_field.setSFRotation(rot)
        self_node.resetPhysics()

    knee = 0.30
    HIP_HEIGHT = _hip_h(knee)
    test_hip_offset = 0.0
    print("📐 AYAK BİLEĞİ TARAMASI (diz=0.30, kalça ofseti=0)", flush=True)

    for k in range(-5, 6):
        test_ankle_offset = k * 0.1

        t0 = robot.getTime()
        while robot.getTime() - t0 < 0.8:
            reset()
            apply_leg("L", 0.0, 0.0, 0.0)
            apply_leg("R", 0.0, 0.0, 0.0)
            im_smooth_tick()
            if robot.step(timestep) == -1:
                raise SystemExit
        reset()
        R0 = list(self_node.getOrientation())

        t0 = robot.getTime()
        while robot.getTime() - t0 < 0.6:
            apply_leg("L", 0.0, 0.0, 0.0)
            apply_leg("R", 0.0, 0.0, 0.0)
            im_smooth_tick()
            if robot.step(timestep) == -1:
                raise SystemExit

        Rn = self_node.getOrientation()
        M = [sum(R0[a*3+i] * Rn[a*3+j] for a in range(3)) for i in range(3) for j in range(3)]
        s = (M[7] - M[5]) / 2.0     # x ekseni etrafında işaretli sin(eğim)
        tilt = math.degrees(math.asin(clamp(s, -1.0, 1.0)))
        print(f"   ayak_ofset={test_ankle_offset:+.1f} → eğim(x)={tilt:+6.1f}°", flush=True)

    print("📐 TARAMA BİTTİ", flush=True)
    reset()

STAND_KNEE_INIT = 0.30     # bükük diz
STAND_ANKLE_OFF = -0.35    # tarama sonucu: ayak tabanı yere paralel
STAND_HIP_OFF = 0.0

def startup_stance():
    """Sabit başlangıç duruşu. Düşünce de bu çağrılır: robotu başlangıç noktasına dik koyar."""
    global HIP_HEIGHT, imu_ready, test_ankle_offset, test_hip_offset
    global tilt_roll_f, tilt_pitch_f, rate_roll_f, rate_pitch_f

    if SLIDE_MODE:
        return True
    if trans_field is None or rot_field is None or self_node is None:
        print("❌ Supervisor alanları yok: robot düğümünde supervisor TRUE olmalı", flush=True)
        return True

    HIP_HEIGHT = _hip_h(STAND_KNEE_INIT)
    test_ankle_offset = STAND_ANKLE_OFF
    test_hip_offset = STAND_HIP_OFF
    imu_ready = False
    tilt_roll_f = tilt_pitch_f = rate_roll_f = rate_pitch_f = 0.0

    pos = list(START_POS) if START_POS else list(trans_field.getSFVec3f())
    pos[2] += 0.03
    rot = [0.0, 0.0, 1.0, 0.0]

    # Havada tut: eklemler ve kollar pozisyona otursun
    t0 = robot.getTime()
    while robot.getTime() - t0 < 1.5:
        trans_field.setSFVec3f(pos)
        rot_field.setSFRotation(rot)
        self_node.resetPhysics()
        apply_leg("L", 0.0, 0.0, 0.0)
        apply_leg("R", 0.0, 0.0, 0.0)
        balance_arms()
        apply_torso_sway(0.0)
        im_smooth_tick()
        if robot.step(timestep) == -1:
            raise SystemExit

    # Bırak ve dengeyi aç
    imu_ready = True
    return True

def roll_sweep():
    """Her yan eklemi ayrı oynatıp robotun hangi yöne yattığını ölçer (geri besleme KAPALI)."""
    global imu_ready
    imu_ready = False
    pos = list(START_POS) if START_POS else list(trans_field.getSFVec3f())
    pos[2] += 0.03
    rot = [0.0, 0.0, 1.0, 0.0]

    cases = [
        ("ayak bilekleri +0.10",     {"ankL": 0.10, "ankR": 0.10}),
        ("ayak bilekleri -0.10",     {"ankL": -0.10, "ankR": -0.10}),
        ("kalcalar L+ R+ (+0.10)",   {"hipL": 0.10, "hipR": 0.10}),
        ("kalcalar L- R- (-0.10)",   {"hipL": -0.10, "hipR": -0.10}),
        ("kalcalar L+ R- (acilma)",  {"hipL": 0.10, "hipR": -0.10}),
        ("kalcalar L- R+ (kapanma)", {"hipL": -0.10, "hipR": 0.10}),
    ]
    print("📐 ROLL TARAMASI (+ roll = SOLA yatis, - roll = SAGA yatis)", flush=True)
    for name, off in cases:
        for k in TEST_ROLL_OFF:
            TEST_ROLL_OFF[k] = off.get(k, 0.0)

        t0 = robot.getTime()
        while robot.getTime() - t0 < 0.8:
            trans_field.setSFVec3f(pos)
            rot_field.setSFRotation(rot)
            self_node.resetPhysics()
            apply_leg("L", 0.0, 0.0, 0.0)
            apply_leg("R", 0.0, 0.0, 0.0)
            im_smooth_tick()
            if robot.step(timestep) == -1:
                raise SystemExit

        t0 = robot.getTime()
        while robot.getTime() - t0 < 0.6:
            apply_leg("L", 0.0, 0.0, 0.0)
            apply_leg("R", 0.0, 0.0, 0.0)
            im_smooth_tick()
            if robot.step(timestep) == -1:
                raise SystemExit

        imu = sv_imu()
        r = math.degrees(imu[0]) if imu else float("nan")
        print(f"   {name:28s} -> roll={r:+6.1f} derece", flush=True)

    for k in TEST_ROLL_OFF:
        TEST_ROLL_OFF[k] = 0.0
    print("📐 TARAMA BITTI", flush=True)
    startup_stance()

def sv_imu():
    """Sensörsüz IMU: (roll, pitch, roll_hız, pitch_hız) → radyan. Pozitif = sola / öne eğik."""
    if self_node is None:
        return None
    try:
        R = self_node.getOrientation()        # 9 değer, gövde → dünya
        v = self_node.getVelocity()           # [vx,vy,vz, wx,wy,wz] dünya
    except Exception:
        return None
    if not R or not v:
        return None
    roll = math.asin(clamp(-R[6], -1.0, 1.0))
    pitch = math.asin(clamp(R[7], -1.0, 1.0))
    wx, wy, wz = v[3], v[4], v[5]
    w_bx = R[0]*wx + R[3]*wy + R[6]*wz
    w_by = R[1]*wx + R[4]*wy + R[7]*wz
    return roll, pitch, w_by, w_bx

def update_balance():
    global fb_roll, fb_pitch, tilt_roll_f, tilt_pitch_f, rate_roll_f, rate_pitch_f
    imu = sv_imu()
    if imu is None or not imu_ready:
        fb_roll = fb_pitch = 0.0
        return

    roll_t, pitch_t, rr, rp = imu
    tilt_roll_f += TILT_FILTER * (roll_t - tilt_roll_f)
    tilt_pitch_f += TILT_FILTER * (pitch_t - tilt_pitch_f)
    rate_roll_f += 0.3 * (rr - rate_roll_f)
    rate_pitch_f += 0.3 * (rp - rate_pitch_f)

    if not BALANCE_ENABLED:
        fb_roll = fb_pitch = 0.0
        return

    fb_roll = clamp(ROLL_FB_SIGN * (KP_ROLL * tilt_roll_f + KD_ROLL * rate_roll_f), -FB_LIMIT, FB_LIMIT)
    fb_pitch = clamp(PITCH_FB_SIGN * (KP_PITCH * tilt_pitch_f + KD_PITCH * rate_pitch_f), -FB_LIMIT, FB_LIMIT)

def _flex_sign(name):
    m = motors.get(name)
    if m is None:
        return 1.0
    return 1.0 if abs(m.getMaxPosition()) >= abs(m.getMinPosition()) else -1.0


# --- İŞARET AYARLARI (bacaklar için) ---
LEFT_PITCH_SIGN_MANUAL = 1.0
RIGHT_PITCH_SIGN_MANUAL = -1.0

ANKLE_SIGN = -1.0
FOOT_ROLL_SIGN = -1.0

TEST_STAND = False

LEFT_PITCH_SIGN = (
    LEFT_PITCH_SIGN_MANUAL if LEFT_PITCH_SIGN_MANUAL is not None else _flex_sign("LegLowerL")
)
RIGHT_PITCH_SIGN = (
    RIGHT_PITCH_SIGN_MANUAL if RIGHT_PITCH_SIGN_MANUAL is not None else _flex_sign("LegLowerR")
)

# ============================================================
# DÖNÜŞ / ODOMETRİ AYARLARI
# ============================================================

TURN_STEP_ANGLE = 0.25
TURN_DIR_SIGN = -1.0      # (gerçek adım modu) TURN_LEFT sağa dönüyorsa -1.0 yap
YAW_SIGN_L = 1.0
YAW_SIGN_R = 1.0
HEADING_SIGN = 1.0
TURN_TOL = 0.12
HOME_TOL = 0.05
RETURN_ALIGN_TOL = 0.35
RETURN_TIMEOUT = 120.0

carrying = False

heading = 0.0
pose_x = 0.0
pose_y = 0.0

gait_turn = 0.0
gait_yawL = 0.0
gait_yawR = 0.0
gait_yaw_sw_from = 0.0
gait_yaw_st_from = 0.0
gait_cmd_turned = 0.0
gait_turn_start = 0.0
gait_turn_target = 0.0
gait_walk_target = 0.0
gait_walk_sx = 0.0
gait_walk_sy = 0.0
gait_goal_done = False

SPEED_FACTOR = 1.0


def reset_pose():
    global pose_x, pose_y, heading
    pose_x = 0.0
    pose_y = 0.0
    heading = 0.0


def home_error():
    dist = math.hypot(pose_x, pose_y)
    err = wrap_pi(math.atan2(-pose_y, -pose_x) - heading)
    return dist, err


def _other(side):
    return "L" if side == "R" else "R"


def _yaw_get(side):
    return gait_yawL if side == "L" else gait_yawR


def _yaw_set(side, v):
    global gait_yawL, gait_yawR
    if side == "L":
        gait_yawL = v
    else:
        gait_yawR = v


def turned_angle():
    if gyro or SLIDE_MODE:
        return abs(heading - gait_turn_start)
    return gait_cmd_turned * 0.7


def gait_goal_reached():
    tol = 1e-4 if SLIDE_MODE else TURN_TOL
    if gait_turn:
        return gait_turn_target > 0.0 and turned_angle() >= gait_turn_target - tol
    if gait_walk_target > 0.0:
        return math.hypot(pose_x - gait_walk_sx, pose_y - gait_walk_sy) >= gait_walk_target - 1e-4
    return False


# ============================================================
# BACAK KİNEMATİĞİ (bacak yoksa hiçbir şey yapmaz)
# ============================================================

def leg_ik(x, lift):
    h = HIP_HEIGHT - lift
    d = clamp(math.hypot(x, h), abs(L1 - L2) + 1e-3, L1 + L2 - 1e-3)

    knee = math.pi - math.acos(
        clamp((L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2), -1.0, 1.0)
    )
    hip = math.atan2(x, h) + math.acos(
        clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1.0, 1.0)
    )
    ankle = knee - hip

    return hip, knee, ankle

HIP_PITCH_SIDE = {"L": -1.0, "R": 1.0}
KNEE_SIDE = {"L": 1.0, "R": 1.0}
ANKLE_SIDE = {"L": 1.0, "R": 1.0}

LEG_DIR = -1.0   # hip_pitch eksi = uyluk ileri. Bacaklar ters bükülüyorsa +1.0 yap

HIP_ROLL_SIDE = {"L": 1.0, "R": 1.0}
TEST_ROLL_OFF = {"hipL": 0.0, "hipR": 0.0, "ankL": 0.0, "ankR": 0.0}


def apply_leg(side, x, lift, roll, yaw=0.0):
    if not HAS_LEGS:
        return

    hip, knee, ankle = leg_ik(x, lift)
    safe_knee = max(0.0, min(abs(knee), 1.5))

    # URDF Eksenlerine Göre (InMoovLegLeft.proto):
    # L_hip_yaw     -> axis 0 0 1 (Z ekseni - dönüş)
    # L_hip_roll    -> axis 1 0 0 (X ekseni - yana yatma)
    # L_hip_pitch   -> axis 0 1 0 (Y ekseni - öne/geri)
    # L_knee        -> axis 0 1 0 (Y ekseni)
    # L_ankle_pitch -> axis 0 1 0 (Y ekseni)
    # L_ankle_roll  -> axis 1 0 0 (X ekseni)

    # 1. Hip Yaw (dönüş)
    set_motor(f"{side}_hip_yaw", yaw)

    # 2. Hip Roll (yana yatma) - Ölçüm: +roll -> sağa yatış
    # Bu yüzden -roll yaparak ters çeviriyoruz (sola yatış için)
    hip_roll_val = -roll
    set_motor(f"{side}_hip_roll", hip_roll_val)

    # 3. Hip Pitch (öne/geri) - LEG_DIR ile yön belirlenir
    set_motor(f"{side}_hip_pitch", LEG_DIR * hip)

    # 4. Knee - Her zaman pozitif (0..1.5)
    set_motor(f"{side}_knee", safe_knee)

    # 5. Ankle Pitch (ayak bileği öne/geri) - Ayağın yere düz basması için
    # Kalça ve dizin toplam açısını negatifleyerek dengele
    ankle_pitch_val = -(LEG_DIR * hip + safe_knee)
    set_motor(f"{side}_ankle_pitch", ankle_pitch_val)

    # 6. Ankle Roll (ayak bileği yana yatma) - Kalçanın tersine
    # Hip_roll negatif olduğu için ankle_roll pozitif olmalı
    ankle_roll_val = roll
    set_motor(f"{side}_ankle_roll", ankle_roll_val)

    # 7. Parmaklar (pasif)
    set_motor(f"{side}_toe_prox", 0.0)
    set_motor(f"{side}_toe_dist", 0.0)

    # --- TEMİZLENMİŞ LOG KONTROLÜ ---
    if LEG_DEBUG:
        now = robot.getTime()
        if now - _leg_log_t[side] >= 1.0:
            _leg_log_t[side] = now
            print(
                f"[{side}] hip_roll={hip_roll_val:+.2f} ank_roll={ankle_roll_val:+.2f} "
                f"hip_pitch={LEG_DIR*hip:+.2f} ank_pitch={ankle_pitch_val:+.2f}",
                flush=True
            )

def foot_trajectory(p):
    p %= 1.0
    if p < DUTY:
        u = p / DUTY
        return STEP_LENGTH / 2 - STEP_LENGTH * u, 0.0
    u = (p - DUTY) / (1.0 - DUTY)
    x = -STEP_LENGTH / 2 + STEP_LENGTH * (0.5 - 0.5 * math.cos(math.pi * u))
    z = FOOT_CLEAR * 0.5 * (1.0 - math.cos(2.0 * math.pi * u))
    return x, z


# ============================================================
# KOLLAR / ELLER / KAFA  (InMoov varsa InMoov, yoksa OP3)
# ============================================================

GRAB_DURATION = 2.5 if IM_ARMS else 1.0
RELEASE_DURATION = 2.0 if IM_ARMS else 1.0


def arms_forward():
    if IM_ARMS:
        for side in ("left", "right"):
            im_arm_forward(side)
        if carrying:
            hand_close()
        return

    pose = {
        "ShoulderL": 0.20, "ArmUpperL": 0.35, "ArmLowerL": 0.25,
        "ShoulderR": -0.20, "ArmUpperR": -0.35, "ArmLowerR": -0.25,
    }
    for name, value in pose.items():
        set_motor(name, value)


def arms_down():
    if IM_ARMS:
        for side in ("left", "right"):
            im_arm_rest(side)
        hand_open()
        return

    for name in ("ShoulderL", "ArmUpperL", "ArmLowerL",
                 "ShoulderR", "ArmUpperR", "ArmLowerR"):
        set_motor(name, 0.0)


ARM_BAL_BASE_SY = 0.5      # kollar hafif önde
ARM_BAL_SX = 0.5           # kollar hafif yana açık
ARM_BAL_GAIN = 2.0         # eğime tepki
ARM_BAL_SIGN = 1.0         # kollar yanlış yöne gidiyorsa -1.0 yap

def balance_arms():
    """Öne eğilirse kollar geri, arkaya eğilirse öne gider (karşı ağırlık)."""
    if not IM_ARMS:
        return
    sy = ARM_BAL_BASE_SY - ARM_BAL_SIGN * ARM_BAL_GAIN * tilt_pitch_f
    sy = clamp(sy, 0.0, 1.2)
    for sd in ("left", "right"):
        im_arm_pose(sd, sy=sy, sx=ARM_BAL_SX, elbow=0.3)

def set_arms(left_fwd=0.0, right_fwd=0.0):
    # Jest aktifken kol/el pozu ezilmez (YENİ)
    if gesture_active:
        return

    # Nesne taşınırken kollar önde kalır
    if carrying:
        arms_forward()
        return

    if IM_ARMS:
        if HAS_LEGS and not SLIDE_MODE:
            if left_fwd == 0.0 and right_fwd == 0.0:
                balance_arms()  # dururken denge kolları
            else:
                im_arm_swing("left", left_fwd)
                im_arm_swing("right", right_fwd)
            hand_open()
        else:
            arms_down()
        return

    set_motor("ShoulderL", ARM_SIGN * left_fwd)
    set_motor("ShoulderR", -ARM_SIGN * right_fwd)
    set_motor("ArmUpperL", 1.35)
    set_motor("ArmUpperR", -1.35)
    set_motor("ArmLowerL", 0.0)
    set_motor("ArmLowerR", 0.0)


def head_look():
    set_motor("Neck", 0.0)
    set_motor("Head", 0.0)

def apply_torso_sway(sway):
    """Gövdeyi destek ayağının üstüne yatırır. Ölçüm: eklem + = sağa, - = sola."""
    if SWAY_ROLL <= 1e-6:
        return
    n = clamp(sway * SWAY_SIGN / SWAY_ROLL, -1.0, 1.0)
    for name, amp in TORSO_JOINTS.items():
        if name in im_motors:
            im_set(name, -TORSO_LEAN_SIGN * n * amp)

def stand_still():
    apply_leg("L", pose_foot_x, 0.0, 0.0)
    apply_leg("R", pose_foot_x, 0.0, 0.0)
    set_arms()
    head_look()


# ============================================================
# POZLAR: CROUCH / SIT / STAND_UP
# ============================================================

CROUCH_HEIGHT = 0.83 * (L1 + L2)   # ≈ 0.58 m
SIT_HEIGHT = 0.74 * (L1 + L2)      # ≈ 0.52 m (güvenli; diz limiti 1.5 rad)
SIT_FOOT_X = 0.02
POSE_TIME = 1.5

pose_active = False
pose_t = 0.0
pose_foot_x = 0.0
pose_h_from = 0.0
pose_h_to = 0.0
pose_x_from = 0.0
pose_x_to = 0.0
pose_b_from = 0.0
pose_b_to = 0.0


def start_pose(name):
    global pose_active, pose_t
    global pose_h_from, pose_h_to, pose_x_from, pose_x_to
    global pose_b_from, pose_b_to

    targets = {
        "CROUCH": (CROUCH_HEIGHT, 0.0, CROUCH_BEND),
        "SIT": (SIT_HEIGHT, SIT_FOOT_X, TORSO_BEND),
        "STAND_UP": (HIP_HEIGHT_STAND, 0.0, 0.0),
    }
    h, x, b = targets[name]

    pose_h_from = HIP_HEIGHT
    pose_h_to = h
    pose_x_from = pose_foot_x
    pose_x_to = x
    pose_b_from = torso_cur
    pose_b_to = b
    pose_t = 0.0
    pose_active = True


def pose_tick():
    global HIP_HEIGHT, pose_foot_x, pose_active, pose_t

    pose_t += dt
    u = clamp(pose_t / POSE_TIME, 0.0, 1.0)
    k = op3_smoothstep(u)

    HIP_HEIGHT = pose_h_from + (pose_h_to - pose_h_from) * k
    pose_foot_x = pose_x_from + (pose_x_to - pose_x_from) * k

    if IM_TORSO:
        im_torso_bend(pose_b_from + (pose_b_to - pose_b_from) * k)

    update_balance()
    stand_still()

    if u >= 1.0:
        pose_active = False
        print("✅ Poz tamamlandı", flush=True)


# ============================================================
# EL SALLAMA (WAVE)
# ============================================================

WAVE_DURATION = 3.5 if IM_ARMS else 3.0
WAVE_FREQ = 2.5
WAVE_AMP = 0.6           # InMoov bilek genliği (rad)
WAVE_SIGN = 1.0          # OP3 kolu ters yöne hareket ediyorsa -1.0 yap
wave_active = False
wave_time = 0.0


def wave_arm_pose(t):
    if IM_ARMS:
        s = IM_ARM_SIGN["right"]
        im_set(J("right_shoulder_x"), 0.0)
        im_set(J("right_shoulder_z"), 0.0)
        im_set(J("right_shoulder_y"), s * SHOULDER_FWD_SIGN * 2.4)
        im_flex(J("right_elbow_x"), 0.6)
        im_set(J("right_wrist_z"), WAVE_AMP * math.sin(2.0 * math.pi * WAVE_FREQ * t))
        return

    set_motor("ShoulderR", 0.0)
    set_motor("ArmUpperR", WAVE_SIGN * -0.4)
    set_motor("ArmLowerR", WAVE_SIGN * (-0.6 + 0.5 * math.sin(2.0 * math.pi * WAVE_FREQ * t)))


# ============================================================
# KONUM (supervisor ile kaydırma - bacak yokken yürüme)
# ============================================================

self_node = None
trans_field = None
rot_field = None
_pose_warned = False

try:
    self_node = robot.getSelf()
    if self_node is not None:
        trans_field = self_node.getField("translation")
        rot_field = self_node.getField("rotation")
except Exception as e:
    print(f"⚠️ Konum alanları alınamadı: {e}", flush=True)

wx = wy = wz = 0.0
wyaw = 0.0

if trans_field is None or rot_field is None:
    trans_field = None
    if SLIDE_MODE:
        print("⚠️ Robot fiziksel olarak kayamaz. Webots'ta robot düğümünde "
              "supervisor = TRUE yap. (Odometri ve olaylar yine çalışır.)", flush=True)
else:
    wx, wy, wz = trans_field.getSFVec3f()
    _r = rot_field.getSFRotation()
    if abs(_r[2]) > 0.99:
        wyaw = _r[3] * (1.0 if _r[2] >= 0 else -1.0)
START_POS = [wx, wy, wz] if trans_field is not None else None

def apply_world_pose():
    global _pose_warned
    if trans_field is None:
        return
    try:
        trans_field.setSFVec3f([wx, wy, wz])
        rot_field.setSFRotation([0.0, 0.0, 1.0, wyaw])
    except Exception as e:
        if not _pose_warned:
            _pose_warned = True
            print(f"⚠️ Konum yazılamadı: {e}", flush=True)


def slide_tick(direction):
    """Bacak yokken: gövdeyi supervisor ile kaydır. Odometri + hedef kontrolü."""
    global wx, wy, wyaw, pose_x, pose_y, heading, gait_goal_done, gait_state

    gait_state = "HOLD_B"     # RETURN mantığı her an karar verebilsin

    lin = 0.0
    ang = 0.0

    if gait_turn:
        ang = gait_turn * SLIDE_TURN_SIGN * TURN_SPEED * SPEED_FACTOR
    else:
        lin = WALK_SPEED * SPEED_FACTOR * (1.0 if direction == "FORWARD" else -1.0)

    dl = lin * dt
    da = ang * dt

    if gait_turn and gait_turn_target > 0.0:
        rem = max(0.0, gait_turn_target - turned_angle())
        if abs(da) > rem:
            da = math.copysign(rem, da)

    if (not gait_turn) and gait_walk_target > 0.0:
        rem = max(0.0, gait_walk_target - math.hypot(pose_x - gait_walk_sx, pose_y - gait_walk_sy))
        if abs(dl) > rem:
            dl = math.copysign(rem, dl)

    heading += da
    wyaw += da

    fx = wyaw + FRONT_YAW
    wx += dl * math.cos(fx)
    wy += dl * math.sin(fx)

    pose_x += dl * math.cos(heading)
    pose_y += dl * math.sin(heading)

    apply_world_pose()
    set_arms()

    if gait_goal_reached():
        gait_goal_done = True


# ============================================================
# ADIM DURUM MAKİNESİ (gerçek bacaklı yürüme)
# ============================================================

SHIFT_TIME = 0.6 * TSCALE
SWING_TIME = 0.7 * TSCALE
ADVANCE_TIME = 0.6 * TSCALE
HOLD_TIME = 0.20 * TSCALE
MAX_WAIT = 1.2 * TSCALE
GAIT_DEBUG = True

BASE_TIMES = (SHIFT_TIME, SWING_TIME, ADVANCE_TIME, HOLD_TIME)


def set_gait_speed(f):
    """f > 1 hızlı, f < 1 yavaş."""
    global SHIFT_TIME, SWING_TIME, ADVANCE_TIME, HOLD_TIME, SPEED_FACTOR
    SPEED_FACTOR = f
    SHIFT_TIME = BASE_TIMES[0] / f
    SWING_TIME = BASE_TIMES[1] / f
    ADVANCE_TIME = BASE_TIMES[2] / f
    HOLD_TIME = BASE_TIMES[3] / f


gait_state = "SETTLE"
gait_t = 0.0
gait_stable_t = 0.0
gait_swing = "R"
gait_H = 0.0
gait_fL = 0.0
gait_fR = 0.0
gait_sway = 0.0
gait_sway_from = 0.0
gait_sway_to = 0.0
gait_H_from = 0.0
gait_H_to = 0.0
gait_f_from = 0.0
gait_f_to = 0.0
gait_step = STEP_LENGTH
gait_h_from = HIP_HEIGHT


def gait_enter(state):
    global gait_state, gait_t, gait_stable_t
    gait_state = state
    gait_t = 0.0
    gait_stable_t = 0.0
    if GAIT_DEBUG and not SLIDE_MODE:
        print(f"   ↪ {state} (havadaki ayak: {gait_swing})", flush=True)


def gait_init(direction):
    global gait_swing, gait_H, gait_fL, gait_fR, gait_sway, gait_step, gait_h_from
    global gait_turn, gait_yawL, gait_yawR, gait_cmd_turned, gait_turn_start
    global gait_goal_done
    global pose_foot_x

    gait_h_from = HIP_HEIGHT
    pose_foot_x = 0.0
    gait_swing = "R"
    gait_H = 0.0
    gait_fL = 0.0
    gait_fR = 0.0
    gait_sway = 0.0

    gait_turn = {"TURN_LEFT": 1.0, "TURN_RIGHT": -1.0}.get(direction, 0.0)
    gait_yawL = 0.0
    gait_yawR = 0.0
    gait_cmd_turned = 0.0
    gait_turn_start = heading
    gait_goal_done = False

    if gait_turn:
        gait_step = 0.0
    else:
        gait_step = STEP_SIGN * STEP_LENGTH * (1.0 if direction == "FORWARD" else -1.0)
    gait_enter("SETTLE")


def gait_wait_done():
    global gait_stable_t

    if not imu_ready:
        gait_stable_t = 0.0
        return False

    calm = (
        abs(tilt_roll_f) < TILT_OK
        and abs(tilt_pitch_f) < TILT_OK
        and abs(rate_roll_f) < RATE_OK
        and abs(rate_pitch_f) < RATE_OK
    )

    # Denge bozulursa kararlı bekleme süresini baştan başlat.
    if calm:
        gait_stable_t += dt
    else:
        gait_stable_t = 0.0

    return gait_stable_t >= HOLD_TIME

def gait_start_shift():
    global gait_sway_from, gait_sway_to
    gait_sway_from = gait_sway
    gait_sway_to = SWAY_SIGN * (SWAY_ROLL if gait_swing == "R" else -SWAY_ROLL)
    gait_enter("SHIFT")

def gait_tick(direction):
    global gait_t, gait_swing, gait_H, gait_fL, gait_fR, gait_sway, HIP_HEIGHT
    global gait_sway_from, gait_sway_to, gait_H_from, gait_H_to
    global gait_f_from, gait_f_to
    global gait_yaw_sw_from, gait_yaw_st_from, gait_cmd_turned
    global pose_x, pose_y, gait_goal_done

    gait_t += dt
    lift = 0.0
    a = gait_turn * TURN_DIR_SIGN * TURN_STEP_ANGLE

    if gait_state == "SETTLE":

        k = op3_smoothstep(gait_t / CROUCH_RAMP_TIME)
        HIP_HEIGHT = gait_h_from + (HIP_HEIGHT_WALK - gait_h_from) * k

        if gait_t >= max(SETTLE_TIME, CROUCH_RAMP_TIME):
            HIP_HEIGHT = HIP_HEIGHT_WALK
            gait_enter("SETTLE_HOLD")

    elif gait_state == "SETTLE_HOLD":

        if gait_wait_done():
            gait_start_shift()

    elif gait_state == "SHIFT":

        u = clamp(gait_t / SHIFT_TIME, 0.0, 1.0)
        gait_sway = gait_sway_from + (gait_sway_to - gait_sway_from) * op3_smoothstep(u)

        if u >= 1.0:
            gait_enter("HOLD_A")

    elif gait_state == "HOLD_A":

        if gait_wait_done():

            if gait_swing == "R":
                gait_f_from = gait_fR
                gait_f_to = gait_fL + gait_step
            else:
                gait_f_from = gait_fL
                gait_f_to = gait_fR + gait_step

            gait_yaw_sw_from = _yaw_get(gait_swing)
            gait_enter("SWING")

    elif gait_state == "SWING":

        u = clamp(gait_t / SWING_TIME, 0.0, 1.0)

        pos = gait_f_from + (gait_f_to - gait_f_from) * (0.5 - 0.5 * math.cos(math.pi * u))
        lift = FOOT_CLEAR * 0.5 * (1.0 - math.cos(2.0 * math.pi * u))

        if gait_swing == "R":
            gait_fR = pos
        else:
            gait_fL = pos

        if gait_turn:
            _yaw_set(
                gait_swing,
                gait_yaw_sw_from + (a - gait_yaw_sw_from) * op3_smoothstep(u)
            )

        if u >= 1.0:
            lift = 0.0
            gait_enter("LAND")

    elif gait_state == "LAND":

        if gait_wait_done():
            gait_H_from = gait_H
            gait_H_to = 0.5 * (gait_fL + gait_fR)
            gait_sway_from = gait_sway
            gait_sway_to = 0.0
            gait_yaw_sw_from = _yaw_get(gait_swing)
            gait_yaw_st_from = _yaw_get(_other(gait_swing))
            gait_enter("ADVANCE")

    elif gait_state == "ADVANCE":

        u = clamp(gait_t / ADVANCE_TIME, 0.0, 1.0)
        k = op3_smoothstep(u)

        prev_H = gait_H
        gait_H = gait_H_from + (gait_H_to - gait_H_from) * k
        gait_sway = gait_sway_from + (gait_sway_to - gait_sway_from) * k

        d = gait_H - prev_H
        pose_x += d * math.cos(heading)
        pose_y += d * math.sin(heading)

        if gait_turn:
            _yaw_set(gait_swing, gait_yaw_sw_from * (1.0 - k))
            _yaw_set(
                _other(gait_swing),
                gait_yaw_st_from + (-a - gait_yaw_st_from) * k
            )

        if u >= 1.0:
            if gait_turn:
                gait_cmd_turned += TURN_STEP_ANGLE
            gait_enter("HOLD_B")

    elif gait_state == "HOLD_B":

        if gait_wait_done():
            if gait_goal_reached():
                gait_goal_done = True
            else:
                gait_swing = "L" if gait_swing == "R" else "R"
                gait_start_shift()

    xL = gait_fL - gait_H
    xR = gait_fR - gait_H

    zL = lift if gait_swing == "L" else 0.0
    zR = lift if gait_swing == "R" else 0.0

    apply_leg("L", xL, zL, gait_sway, yaw=gait_yawL)
    apply_leg("R", xR, zR, gait_sway, yaw=gait_yawR)

    apply_torso_sway(gait_sway)

    ref = max(abs(gait_step), STEP_LENGTH)
    nL = clamp(xL / ref, -1.0, 1.0)
    nR = clamp(xR / ref, -1.0, 1.0)
    set_arms(-nL * ARM_SWING, -nR * ARM_SWING)


def manual_walk_tick(direction="FORWARD", tilt_x=0.0, tilt_y=0.0):
    global walk_time

    if walk_time == 0.0:
        gait_init(direction)

    walk_time += dt

    if SLIDE_MODE:
        slide_tick(direction)
    else:
        update_balance()
        gait_tick(direction)

    head_look()


# ============================================================
# PC AJANI OLAYLARI
# ============================================================

def send_task_event(event, extra=None):
    """Olayı ayrı thread'de gönderir; sunucu yoksa simülasyon takılmaz.
    extra: dict → ek veri (ör. {"room": "mutfak"})"""

    def _send():
        try:
            payload = {"event": event}
            if extra:
                payload.update(extra)
            response = requests.post(
                f"{PC_AGENT_URL}/task_event",
                json=payload,
                timeout=2
            )
            print(f"📡 TASK EVENT → {event}{' ' + str(extra) if extra else ''} | HTTP {response.status_code}", flush=True)
        except Exception as e:
            print(f"⚠️ PC Ajanı TASK EVENT hatası: {e}", flush=True)

    threading.Thread(target=_send, daemon=True).start()

# ============================================================
# GRAB / RELEASE
# ============================================================

def grab_action():
    global carrying
    print("✋ GRAB hareketi başlıyor...", flush=True)

    stand_still()

    if IM_ARMS:
        # Önce kollar öne + el açık, sonra parmaklar kapanır (ana döngüde)
        carrying = False
        hand_open()
        for side in ("left", "right"):
            im_arm_forward(side)
    else:
        carrying = True
        arms_forward()


def release_action():
    global carrying
    print("🤲 RELEASE hareketi başlıyor...", flush=True)

    carrying = False
    if IM_ARMS:
        hand_open()          # önce el açılır, kol bir süre önde kalır
    else:
        arms_down()


# ============================================================
# TASK DURUMLARI
# ============================================================

turn_back_active = False
turn_back_time = 0.0

return_active = False
return_time = 0.0
return_mode = None

walk_goal_active = False

grabbing = False
walking = False

walk_dir = "FORWARD"

grab_time = 0.0
release_time = 0.0

grab_event_sent = False
turn_event_sent = False
home_event_sent = False
release_event_sent = False

TURN_BACK_DIR = "TURN_LEFT"
turn_event_name = "TURN_DONE"

current_command = "NONE"
cmd_seq = 0
command_lock = threading.Lock()


def socket_server():

    global current_command, cmd_seq

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        s.bind(("0.0.0.0", 6060))
    except OSError as e:
        print(
            f"❌ Port 6060 kullanımda: {e}\n"
            f"   Eski controller hâlâ açık olabilir. PyCharm'daki eski "
            f"Run sekmesini durdurup yeniden çalıştır.",
            flush=True
        )
        return

    s.listen(5)

    print("🔌 Socket dinliyor: port 6060", flush=True)

    while True:
        try:
            conn, addr = s.accept()
            data = conn.recv(1024).decode("utf-8").strip()

            if data:
                if data == "SET_HOME":
                    reset_pose()
                    print("🏠 Ev konumu ayarlandı", flush=True)

                elif data == "GET_SCREENSHOT":
                    try:
                        import base64
                        screenshot_path = os.path.join(
                            os.environ.get("TEMP", "C:\\Temp"),
                            "webots_screenshot.png"
                        )
                        robot.exportImage(screenshot_path, 80)
                        with open(screenshot_path, "rb") as f:
                            img_b64 = base64.b64encode(f.read()).decode("utf-8")
                        conn.sendall(img_b64.encode("utf-8"))
                        print(f"📸 Ekran görüntüsü gönderildi ({len(img_b64)} byte base64)", flush=True)
                    except Exception as e:
                        print(f"⚠️ Ekran görüntüsü hatası: {e}", flush=True)
                        conn.sendall(b"")

                elif data == "GET_CAMERA":
                    try:
                        import base64
                        cam = camera
                        if cam:
                            pass
                            img = True
                            if img:
                                cam_path = os.path.join(
                                    os.environ.get("TEMP", "C:\\Temp"),
                                    "webots_camera.jpg"
                                )
                                pass
                                with open(cam_path, "rb") as f:
                                    img_b64 = base64.b64encode(f.read()).decode("utf-8")
                                conn.sendall(img_b64.encode("utf-8"))
                                print(f"📷 Kamera görüntüsü gönderildi ({len(img_b64)} byte base64)", flush=True)
                            else:
                                print("⚠️ Kamera görüntüsü boş", flush=True)
                                conn.sendall(b"")
                        else:
                            print("⚠️ Kamera cihazı bulunamadı", flush=True)
                            conn.sendall(b"")
                    except Exception as e:
                        print(f"⚠️ Kamera hatası: {e}", flush=True)
                        conn.sendall(b"")

                else:
                    with command_lock:
                        if (data != current_command or ":" in data or data == "WAVE"
                                or data.split(":")[0] in GESTURE_CMDS):
                            cmd_seq += 1
                        current_command = data

                    print(f"📩 Komut geldi: {data}", flush=True)

            conn.close()

        except Exception as e:
            print(f"⚠️ Socket hata: {e}", flush=True)


threading.Thread(target=socket_server, daemon=True).start()

# ============================================================
# MOTOR LİMİT LİSTESİ
# ============================================================

for name in motor_names:
    if name in motors:
        print(f"{name:15s}  min={motors[name].getMinPosition():.4f}  "
              f"max={motors[name].getMaxPosition():.4f}", flush=True)

for n, (lo, hi) in im_limits.items():
    print(f"{n:42s} min={lo:+.2f} max={hi:+.2f}", flush=True)

print("=" * 50, flush=True)

# ============================================================
# KALİBRASYON DEĞİŞKENLERİ
# ============================================================

cal_names = [n for n in im_motors
             if not n.startswith("i01.leftHand") and not n.startswith("i01.rightHand")]
cal_idx = -1
cal_t = 0.0
CAL_SECONDS = 4.0

# ============================================================
# DÜŞME ALGILAMA + OTOMATİK YÜRÜYÜŞ ARAMA
# ============================================================
import json

RANGES = {
    "step":      (0.03, 0.08),
    "sway":      (0.04, 0.10),
    "hold":      (0.0, 0.5),
    "shift":     (0.4, 1.5),
    "swing":     (0.4, 1.4),
    "advance":   (0.4, 1.5),
    "clear":     (0.02, 0.08),
    "kp_pitch":  (0.0, 1.0),
    "kd_pitch":  (0.0, 0.4),
    "kp_roll":   (0.0, 2.0),
    "kd_roll":   (0.0, 0.4),
    "hip_fb":    (-0.15, 0.15),
    "ankle_off": (-0.42, -0.28),
}
SIGN_KEYS = ("sway_sign", "pitch_sign", "roll_sign")

def is_fallen():
    if self_node is None:
        return False
    try:
        R = self_node.getOrientation()
    except Exception:
        return False
    return bool(R) and R[8] < FALL_UP_MIN      # R[8] = gövde z ekseninin dünya z bileşeni


def get_params():
    return {
        "step": STEP_LENGTH, "sway": SWAY_ROLL,
        "shift": BASE_TIMES[0], "swing": BASE_TIMES[1],
        "advance": BASE_TIMES[2], "hold": BASE_TIMES[3],
        "clear": FOOT_CLEAR,
        "kp_pitch": KP_PITCH, "kd_pitch": KD_PITCH,
        "kp_roll": KP_ROLL, "kd_roll": KD_ROLL,
        "hip_fb": HIP_FB_GAIN, "ankle_off": STAND_ANKLE_OFF,
        "sway_sign": SWAY_SIGN, "pitch_sign": PITCH_FB_SIGN, "roll_sign": ROLL_FB_SIGN,
    }


def apply_params(p):
    global STEP_LENGTH, SWAY_ROLL, BASE_TIMES, FOOT_CLEAR
    global KP_PITCH, KD_PITCH, KP_ROLL, KD_ROLL, HIP_FB_GAIN, STAND_ANKLE_OFF
    global SWAY_SIGN, PITCH_FB_SIGN, ROLL_FB_SIGN
    STEP_LENGTH = p["step"]; SWAY_ROLL = p["sway"]; FOOT_CLEAR = p["clear"]
    BASE_TIMES = (p["shift"], p["swing"], p["advance"], p["hold"])
    KP_PITCH = p["kp_pitch"]; KD_PITCH = p["kd_pitch"]
    KP_ROLL = p["kp_roll"]; KD_ROLL = p["kd_roll"]
    HIP_FB_GAIN = p["hip_fb"]; STAND_ANKLE_OFF = p["ankle_off"]
    SWAY_SIGN = p["sway_sign"]; PITCH_FB_SIGN = p["pitch_sign"]; ROLL_FB_SIGN = p["roll_sign"]
    set_gait_speed(1.0)


def save_params(p, score=None):
    try:
        with open(GAIT_FILE, "w", encoding="utf-8") as f:
            json.dump({"score": score, "params": p}, f, indent=2)
        print(f"💾 Parametreler kaydedildi: {GAIT_FILE}", flush=True)
    except Exception as e:
        print(f"⚠️ Kaydedilemedi: {e}", flush=True)


def load_params():
    if not os.path.exists(GAIT_FILE):
        return None
    try:
        with open(GAIT_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        p = get_params()
        p.update(d.get("params", {}))
        apply_params(p)
        print(f"📂 Yürüyüş parametreleri yüklendi (skor={d.get('score')})", flush=True)
        return p
    except Exception as e:
        print(f"⚠️ Parametre dosyası okunamadı: {e}", flush=True)
        return None


def mutate(p, s):
    q = dict(p)
    for k, (lo, hi) in RANGES.items():
        q[k] = clamp(q[k] + random.gauss(0.0, s * (hi - lo)), lo, hi)
    for k in SIGN_KEYS:
        if random.random() < 0.02:
            q[k] = -q[k]
    return q

def _dir_text(roll, pitch):
    """roll + = sola, pitch + = öne."""
    parts = []
    if abs(pitch) > 0.1:
        parts.append("ÖNE" if pitch > 0 else "ARKAYA")
    if abs(roll) > 0.1:
        parts.append("SOLA" if roll > 0 else "SAĞA")
    return "+".join(parts) or "belirsiz"


def fmt_params(p):
    return (f"adım={p['step']:.3f} sway={p['sway']:.3f} clear={p['clear']:.3f} | "
            f"shift={p['shift']:.2f} swing={p['swing']:.2f} adv={p['advance']:.2f} hold={p['hold']:.2f} | "
            f"kpP={p['kp_pitch']:.2f} kdP={p['kd_pitch']:.2f} kpR={p['kp_roll']:.2f} kdR={p['kd_roll']:.2f} | "
            f"hipFB={p['hip_fb']:+.2f} ankle={p['ankle_off']:+.2f} | "
            f"işaret: sway={p['sway_sign']:+.0f} pitch={p['pitch_sign']:+.0f} roll={p['roll_sign']:+.0f}")


def log_trial(row):
    try:
        new = not os.path.exists(TRIAL_LOG)
        with open(TRIAL_LOG, "a", encoding="utf-8") as f:
            if new:
                f.write("sure,ileri_m,dustu,dusme_fazi,yon,max_roll,max_pitch,skor\n")
            f.write(",".join(str(x) for x in row) + "\n")
    except Exception as e:
        print(f"⚠️ trial_log yazılamadı: {e}", flush=True)

def run_trial(p):
    """Parametreyle yürüt; ne olduğunu ayrıntılı yazar."""
    global gait_walk_target, gait_turn_target
    apply_params(p)
    gait_walk_target = 0.0
    gait_turn_target = 0.0
    startup_stance()

    R = self_node.getOrientation()
    fx, fy = -R[1] * FORWARD_SIGN, -R[4] * FORWARD_SIGN                 # gövde -y = ileri
    n = math.hypot(fx, fy) or 1.0
    fx, fy = fx / n, fy / n
    p0 = trans_field.getSFVec3f()

    if TRIAL_DEBUG:
        print("   ▶ DENEME: " + fmt_params(p), flush=True)

    gait_init("FORWARD")
    t0 = robot.getTime()
    fell = False
    fall_state = "-"
    fall_dir = "-"
    max_roll = max_pitch = 0.0
    last_print = 0.0

    while robot.getTime() - t0 < TRIAL_TIME:
        update_balance()
        gait_tick("FORWARD")
        head_look()
        im_smooth_tick()
        if robot.step(timestep) == -1:
            raise SystemExit

        max_roll = max(max_roll, abs(tilt_roll_f))
        max_pitch = max(max_pitch, abs(tilt_pitch_f))
        now = robot.getTime() - t0

        if TRIAL_DEBUG and now - last_print >= 1.0:
            last_print = now
            print(f"      t={now:4.1f}s {gait_state:<11} ayak={gait_swing} "
                  f"roll={math.degrees(tilt_roll_f):+5.1f}° pitch={math.degrees(tilt_pitch_f):+5.1f}° "
                  f"fbR={fb_roll:+.2f} fbP={fb_pitch:+.2f}", flush=True)

        if is_fallen():
            fell = True
            fall_state = gait_state
            imu = sv_imu()
            if imu:
                fall_dir = _dir_text(imu[0], imu[1])
            break

    t = robot.getTime() - t0
    p1 = trans_field.getSFVec3f()
    dist = (p1[0] - p0[0]) * fx + (p1[1] - p0[1]) * fy
    score = dist + 0.05 * t - (1.0 if fell else 0.0)

    if fell:
        print(f"   💥 DÜŞTÜ | {t:.1f}s | faz={fall_state} (havadaki ayak {gait_swing}) | yön={fall_dir} | "
              f"max roll={math.degrees(max_roll):.1f}° max pitch={math.degrees(max_pitch):.1f}° | "
              f"ileri={dist:+.2f}m skor={score:+.2f}", flush=True)
    else:
        print(f"   ✅ AYAKTA | {t:.1f}s | max roll={math.degrees(max_roll):.1f}° "
              f"max pitch={math.degrees(max_pitch):.1f}° | ileri={dist:+.2f}m skor={score:+.2f}", flush=True)

    log_trial([f"{t:.1f}", f"{dist:+.3f}", int(fell), fall_state, fall_dir,
               f"{math.degrees(max_roll):.1f}", f"{math.degrees(max_pitch):.1f}", f"{score:+.2f}"])

    run_trial.last_ok = (not fell) and dist >= GOOD_DIST
    return score


def autotune():
    """Düş-kalk-dene: en iyi parametre GOOD_REPEATS kez üst üste GOOD_DIST'i düşmeden geçene kadar sürer."""
    if SLIDE_MODE or self_node is None:
        print("⚠️ AUTOTUNE için bacak ve supervisor gerekli", flush=True)
        return
    print("🧪 AUTOTUNE başladı (bulana kadar sürecek)", flush=True)

    best = load_params() or get_params()
    best_score = run_trial(best)
    streak = 1 if run_trial.last_ok else 0
    s = 0.25
    i = 0

    while streak < GOOD_REPEATS:
        if streak > 0:
            # en iyi parametreyi tekrar doğrula
            best_score = run_trial(best)
            streak = streak + 1 if run_trial.last_ok else 0
            print(f"🔁 Doğrulama | seri={streak}/{GOOD_REPEATS}", flush=True)
            continue

        i += 1
        cand = mutate(best, s)
        sc = run_trial(cand)
        print(f"🧪 Deneme {i:03d} | skor={sc:+.2f} (en iyi {best_score:+.2f})", flush=True)

        if sc > best_score:
            best, best_score = cand, sc
            save_params(best, best_score)
            print("   🌟 YENİ EN İYİ: " + fmt_params(best), flush=True)
            streak = 1 if run_trial.last_ok else 0

        s = max(0.05, s * 0.98)
        if i % 25 == 0:
            s = 0.25      # takılırsa aramayı yeniden genişlet

    apply_params(best)
    startup_stance()
    print(f"🏆 BULUNDU | skor={best_score:+.2f} | gait_params.json kaydedildi", flush=True)

# ============================================================
# WEBOTS BAŞLANGIÇ ADIMI
# ============================================================

robot.step(timestep)

print("✅ CANONOT Controller başladı", flush=True)
print(f"🤖 Mod: {'InMoov (kayarak yürüme)' if SLIDE_MODE else 'Bacaklı adım modu'}", flush=True)
print(f"🖐️ Jest komutları: {', '.join(sorted(GESTURES))}", flush=True)
print("🔧 Doğrudan: JOINT:<eklem>:<rad> | FINGER:<left|right|both>:<parmak>:<0-1> | LIST_JOINTS",
      flush=True)

head_look()
load_params()

if not startup_stance():
    raise SystemExit

if AUTOTUNE_ON_START or AUTOTUNE_FOREVER:
    autotune()

reset_pose()

with command_lock:
    if TEST_STAND or not AUTO_START_WALK:
        current_command = "STOP"
    else:
        current_command = "MOVE_FORWARD"
    cmd_seq += 1

walking = False
walk_time = 0.0
walk_phase = 0.0
walk_dir = "FORWARD"

last_seq = 0
last_walk_log = 0.0

FOOT_COMBOS = [(1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0)]
TEST_ROLL = 0.10
test_half = -1
SIGN_COMBO_SECONDS = 6.0
test_t = 0.0
test_combo = -1

print("▶️ CANONOT hazır, komut bekliyor", flush=True)

# ============================================================
# ANA DÖNGÜ
# ============================================================

while robot.step(timestep) != -1:
    # CAM_LOOP_SAVE
    if camera and int(robot.getTime() * 1000 / timestep) % 5 == 0:
        try:
            camera.saveImage(os.path.join(os.environ.get("TEMP", "C:\\Temp"), "webots_camera.jpg"), 80)
        except Exception as e:
            print("Kamera kaydetme hatasi:", e, flush=True)

    # --------------------------------------------------------
    # KALİBRASYON MODU (sadece InMoov eklemleri)
    # --------------------------------------------------------

    if CALIBRATE and cal_names:
        cal_t += dt
        idx = int(cal_t // CAL_SECONDS) % len(cal_names)
        if idx != cal_idx:
            for n in im_motors:
                im_target[n] = clamp(0.0, *im_limits[n])
            cal_idx = idx
            print(f"🧪 {cal_names[idx]} oynatılıyor...", flush=True)
        lo, hi = im_limits[cal_names[idx]]
        lo, hi = max(lo, -1.5), min(hi, 1.5)
        u = 0.5 - 0.5 * math.cos(2.0 * math.pi * (cal_t % CAL_SECONDS) / CAL_SECONDS)
        im_set(cal_names[idx], lo + (hi - lo) * u)
        im_smooth_tick()
        continue

    # --------------------------------------------------------
    # KOMUTU AL
    # --------------------------------------------------------

    with command_lock:
        cmd = current_command
        seq = cmd_seq

    if HAS_LEGS and not SLIDE_MODE and is_fallen():
        print("💥 Düştü → başlangıç noktasında kaldırılıyor", flush=True)
        walking = turn_back_active = walk_goal_active = return_active = False
        pose_active = wave_active = False
        walk_time = 0.0
        startup_stance()
        send_task_event("FELL")
        continue

    # --------------------------------------------------------
    # YÖN (gyro z ekseni, birikimli) - kayarak yürürken odometri kendisi tutar
    # --------------------------------------------------------

    if gyro and not SLIDE_MODE:
        try:
            heading += HEADING_SIGN * gyro.getValues()[2] * dt
        except Exception:
            pass

    tilt_x = 0.0
    tilt_y = 0.0

    if accel:
        try:
            ax, ay, az = accel.getValues()
            if abs(az) > 0.001:
                tilt_x = ax / 9.81
                tilt_y = ay / 9.81
        except Exception:
            pass

    # --------------------------------------------------------
    # TEST_STAND (sadece bacaklı robot)
    # --------------------------------------------------------

    if TEST_STAND and HAS_LEGS:

        test_t += dt

        idx = int(test_t // SIGN_COMBO_SECONDS) % len(FOOT_COMBOS)
        half = 0 if (test_t % SIGN_COMBO_SECONDS) < SIGN_COMBO_SECONDS / 2 else 1

        if idx != test_combo or half != test_half:
            test_combo = idx
            test_half = half
            ANKLE_SIGN, FOOT_ROLL_SIGN = FOOT_COMBOS[idx]

            if half == 0:
                print(f"🧪 AYAK KOMBİNASYONU {idx + 1}/4 → "
                      f"ANKLE_SIGN={ANKLE_SIGN} FOOT_ROLL_SIGN={FOOT_ROLL_SIGN}", flush=True)
                print("   a) düz duruş: taban yere düz mü?", flush=True)
            else:
                print("   b) yana eğik duruş: taban yine düz mü?", flush=True)

        roll_test = 0.0 if half == 0 else TEST_ROLL

        apply_leg("L", 0.0, 0.0, roll_test)
        apply_leg("R", 0.0, 0.0, roll_test)
        set_arms()
        head_look()

    # --------------------------------------------------------
    # KOMUT DEĞİŞTİ
    # --------------------------------------------------------

    if seq != last_seq:

        last_seq = seq

        print(f"🤖 Komut: {cmd}", flush=True)

        walking = False
        grabbing = False
        turn_back_active = False
        return_active = False
        walk_goal_active = False
        gait_turn_target = 0.0
        gait_walk_target = 0.0
        set_gait_speed(1.0)
        pose_active = False
        wave_active = False
        gesture_active = False
        gesture_running = False

        base, _, arg = cmd.partition(":")

        if cmd == "GRAB":

            grabbing = True
            grab_time = 0.0
            grab_event_sent = False
            grab_action()
            print("✋ Nesne kavranıyor...", flush=True)

        elif base in ("TURN_LEFT", "TURN_RIGHT"):

            walk_time = 0.0
            walk_dir = base
            stand_still()

            if arg:
                try:
                    gait_turn_target = math.radians(float(arg))
                except ValueError:
                    gait_turn_target = math.radians(90.0)
                turn_back_active = True
                turn_event_name = "ANGLE_DONE"
                turn_event_sent = False
                print(f"↪️ {base} {math.degrees(gait_turn_target):.0f}°", flush=True)
            else:
                walking = True
                print(f"↪️ {base} (sürekli)", flush=True)

        elif base == "FORWARD" and arg:

            try:
                dist_m = float(arg) / 100.0
            except ValueError:
                dist_m = 0.30

            walk_time = 0.0
            walk_dir = "FORWARD"
            gait_walk_target = dist_m
            gait_walk_sx, gait_walk_sy = pose_x, pose_y
            walk_goal_active = True
            stand_still()
            print(f"⬆️ {dist_m * 100:.0f} cm ileri", flush=True)

        elif cmd == "TURN_BACK":

            walk_time = 0.0
            walk_dir = TURN_BACK_DIR
            gait_turn_target = math.pi
            turn_back_active = True
            turn_event_name = "TURN_DONE"
            turn_event_sent = False
            stand_still()
            print("🔄 TURN_BACK başladı → 180° dönüş", flush=True)

        elif cmd == "RETURN":

            return_active = True
            return_time = 0.0
            return_mode = None
            home_event_sent = False
            print("🏠 RETURN başladı → eve doğru", flush=True)

        elif cmd == "RELEASE":

            release_time = 0.0
            release_event_sent = False
            release_action()
            print("🤲 Nesne bırakılıyor...", flush=True)

        elif cmd in ("CROUCH", "SIT", "STAND_UP"):

            carrying = False
            start_pose(cmd)
            print(f"🧎 {cmd} başladı", flush=True)

        elif cmd == "WAVE":

            carrying = False
            wave_active = True
            wave_time = 0.0
            stand_still()
            print("👋 El sallıyor", flush=True)

        elif cmd == "STOP":

            carrying = False
            stand_still()
            print("🛑 Durdu.", flush=True)

        elif cmd in ("MOVE_FORWARD_FAST", "MOVE_FORWARD_SLOW"):

            set_gait_speed(1.6 if cmd == "MOVE_FORWARD_FAST" else 0.6)
            walk_time = 0.0
            walk_phase = 0.0
            walk_dir = "FORWARD"
            stand_still()
            walking = True
            print(f"⬆️ İleri yürüyor ({cmd})", flush=True)

        elif cmd in ("START", "MOVE_FORWARD"):

            walk_time = 0.0
            walk_phase = 0.0
            walk_dir = "FORWARD"
            stand_still()
            walking = True
            print("⬆️ İleri yürüyor", flush=True)

        elif cmd == "MOVE_BACKWARD":

            walk_time = 0.0
            walk_phase = 0.0
            walk_dir = "BACKWARD"
            stand_still()
            walking = True
            print("⬇️ Geri yürüyor", flush=True)



        # ---- YENİ: InMoov jest / el / parmak / gövde / kafa komutları ----

        elif base in GESTURES:

            start_gesture(base, arg)
            print(f"🖐️ Jest: {cmd}", flush=True)

        elif base == "JOINT":

            cmd_joint(arg)
            gesture_active = True  # doğrudan sürülen kol/el pozu ezilmesin

        elif base == "FINGER":

            cmd_finger(arg)
            gesture_active = True

        elif cmd == "GET_ROOM":
            room = get_current_room()
            print(f"🏠 Şu anki oda: {room}", flush=True)
            send_task_event("ROOM_INFO", {"room": room})

        elif cmd == "LIST_JOINTS":

            list_joints()

        elif cmd == "ROLL_SWEEP":

            roll_sweep()
            stand_still()

        elif cmd == "AUTOTUNE":

            autotune()
            stand_still()

        elif cmd == "NONE":

            stand_still()

    # --------------------------------------------------------
    # GRAB DURUMU
    # --------------------------------------------------------

    if grabbing:

        grab_time += dt

        if IM_ARMS:
            if grab_time < GRAB_DURATION * 0.5:
                for side in ("left", "right"):
                    im_arm_forward(side)
                hand_open()
            else:
                carrying = True
                arms_forward()          # parmaklar kapanır
        else:
            arms_forward()

        if grab_time >= GRAB_DURATION:

            grabbing = False
            carrying = True
            arms_forward()

            print("✋ GRAB tamamlandı → GRAB_DONE", flush=True)

            if not grab_event_sent:
                grab_event_sent = True
                send_task_event("GRAB_DONE")

    # --------------------------------------------------------
    # RELEASE DURUMU
    # --------------------------------------------------------

    if (
        cmd == "RELEASE"
        and not grabbing
        and not walking
        and not turn_back_active
        and not return_active
        and not walk_goal_active
    ):

        release_time += dt

        if IM_ARMS and release_time < RELEASE_DURATION * 0.5:
            for side in ("left", "right"):
                im_arm_forward(side)
            hand_open()
        else:
            arms_down()

        if release_time >= RELEASE_DURATION:

            stand_still()

            if not release_event_sent:
                release_event_sent = True
                print("🤲 RELEASE tamamlandı → RELEASE_DONE", flush=True)
                send_task_event("RELEASE_DONE")

    # --------------------------------------------------------
    # AÇILI DÖNÜŞ (TURN_BACK, TURN_LEFT:90 ...)
    # --------------------------------------------------------

    if turn_back_active:

        manual_walk_tick(walk_dir, tilt_x, tilt_y)

        if gait_goal_done:

            turn_back_active = False
            stand_still()

            print(
                f"🔄 Dönüş tamamlandı: {math.degrees(turned_angle()):.0f}° "
                f"→ {turn_event_name}",
                flush=True
            )

            if not turn_event_sent:
                turn_event_sent = True
                send_task_event(turn_event_name)

    # --------------------------------------------------------
    # MESAFELİ İLERİ (FORWARD:30)
    # --------------------------------------------------------

    if walk_goal_active:

        manual_walk_tick("FORWARD", tilt_x, tilt_y)

        if gait_goal_done:

            walk_goal_active = False
            stand_still()

            print("⬆️ İleri tamamlandı → MOVE_DONE", flush=True)
            send_task_event("MOVE_DONE")

    # --------------------------------------------------------
    # RETURN: odometriyle eve dön
    # --------------------------------------------------------

    if return_active:

        return_time += dt
        dist, err = home_error()
        boundary = return_mode is None or gait_state in ("HOLD_B", "SETTLE_HOLD")

        if boundary:

            if dist <= HOME_TOL or return_time >= RETURN_TIMEOUT:
                want = "DONE"
            elif abs(err) > RETURN_ALIGN_TOL and dist > 2 * HOME_TOL:
                want = "TURN_LEFT" if err > 0 else "TURN_RIGHT"
            elif (SLIDE_MODE and return_mode in ("TURN_LEFT", "TURN_RIGHT")
                  and abs(err) > 0.05 and dist > 2 * HOME_TOL):
                # kayarak yürürken dönüşü tam hizalanana kadar sürdür
                want = "TURN_LEFT" if err > 0 else "TURN_RIGHT"
            else:
                want = "FORWARD"

            if want == "DONE":

                return_active = False
                return_mode = None
                stand_still()

                print(f"🏠 RETURN tamamlandı (kalan {dist:.2f} m) → HOME_REACHED", flush=True)

                if not home_event_sent:
                    home_event_sent = True
                    send_task_event("HOME_REACHED")

            elif want != return_mode:

                return_mode = want
                walk_time = 0.0
                walk_dir = want
                gait_turn_target = 0.0
                gait_walk_target = 0.0

                print(
                    f"🏠 RETURN → {want} | dist={dist:.2f} m "
                    f"hata={math.degrees(err):+.0f}°",
                    flush=True
                )

        if return_active:
            manual_walk_tick(walk_dir, tilt_x, tilt_y)

    # --------------------------------------------------------
    # NORMAL WALK
    # --------------------------------------------------------

    if walking and not return_active:

        manual_walk_tick(walk_dir, tilt_x, tilt_y)

        if walk_time - last_walk_log >= 1.0:

            last_walk_log = walk_time

            print(
                f"🚶 WALK | {gait_state} | yön={walk_dir} | t={walk_time:.1f} | "
                f"heading={math.degrees(heading):+.0f}° "
                f"pos=({pose_x:+.2f},{pose_y:+.2f}) | "
                f"roll={math.degrees(tilt_roll_f):+.1f}° "
                f"pitch={math.degrees(tilt_pitch_f):+.1f}°",
                flush=True
            )

    # --------------------------------------------------------
    # EL SALLAMA
    # --------------------------------------------------------

    if wave_active:

        wave_time += dt
        update_balance()
        stand_still()
        wave_arm_pose(wave_time)

        if wave_time >= WAVE_DURATION:
            wave_active = False
            stand_still()
            print("👋 El sallama bitti", flush=True)

    # --------------------------------------------------------
    # JEST ANİMASYONU / ZAMANLAYICI (YENİ)
    # --------------------------------------------------------

    if gesture_running:
        gesture_tick()

    # --------------------------------------------------------
    # POZ GEÇİŞİ (CROUCH / SIT / STAND_UP)
    # --------------------------------------------------------

    if pose_active:
        pose_tick()

    # --------------------------------------------------------
    # DURURKEN DENGE (STOP / NONE / poz tutma)
    # --------------------------------------------------------

    if (not walking and not turn_back_active and not walk_goal_active
            and not return_active and not TEST_STAND
            and not pose_active and not wave_active):
        update_balance()
        apply_leg("L", pose_foot_x, 0.0, 0.0)
        apply_leg("R", pose_foot_x, 0.0, 0.0)

    # --------------------------------------------------------
    # INMOOV EKLEMLERİNİ YUMUŞAK SÜR
    # --------------------------------------------------------

    im_smooth_tick()
