"""Demande au système de faire passer le fil audio avant les autres."""
import os
import resource
import shutil
import subprocess
import threading

_PRIORITE_DIRECTE = 70
_PRIORITE_RTKIT = 20
_LIMITE_US = 200_000  # exigée par RealtimeKit : temps maximal sans jamais attendre


def demander():
    """À appeler depuis le fil audio. Renvoie une phrase courte pour l'interface."""
    try:
        os.sched_setscheduler(0, os.SCHED_FIFO, os.sched_param(_PRIORITE_DIRECTE))
        return "temps réel"
    except OSError:
        pass
    if _rtkit():
        return "temps réel (RealtimeKit)"
    return "normale"


def _rtkit():
    if not shutil.which("busctl"):
        return False
    try:
        _, dur = resource.getrlimit(resource.RLIMIT_RTTIME)
        if dur == resource.RLIM_INFINITY or dur > _LIMITE_US:
            resource.setrlimit(resource.RLIMIT_RTTIME, (_LIMITE_US, _LIMITE_US))
        service = "org.freedesktop.RealtimeKit1"
        resultat = subprocess.run(
            ["busctl", "--system", "call", service, "/org/freedesktop/RealtimeKit1", service,
             "MakeThreadRealtimeWithPID", "ttu",
             str(os.getpid()), str(threading.get_native_id()), str(_PRIORITE_RTKIT)],
            capture_output=True, timeout=3,
        )
        return resultat.returncode == 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
