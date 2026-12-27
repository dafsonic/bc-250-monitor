#!/usr/bin/env python3
"""Saude dos discos NVMe (root, de hora em hora): le o SMART com o smartctl e guarda so os numeros uteis, sem numero de serie."""
import glob
import json
import os
import subprocess
import sys
import time

ARQ = '/run/bc250-saude/discos.json'
r = {}
for d in sorted(glob.glob('/sys/class/nvme/nvme*')):
    n = os.path.basename(d)
    try:
        j = json.loads(subprocess.run(['smartctl', '-H', '-A', '-j', f'/dev/{n}'], capture_output=True, text=True, timeout=30).stdout)
        s = j['nvme_smart_health_information_log']
        for b in glob.glob(f'{d}/nvme*n*'):
            r[os.path.basename(b)] = {
                'ok': bool(j['smart_status']['passed']) and s['critical_warning'] == 0, 'gasto': s['percentage_used'], 'reserva': s['available_spare'],
                'reserva_min': s['available_spare_threshold'], 'erros': s['media_errors'], 'horas': s['power_on_hours'],
                'bruscos': s['unsafe_shutdowns'], 'escrito': s['data_units_written'] * 512000}
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        print(n, repr(e), file=sys.stderr)
with open(ARQ + '.tmp', 'w') as f:
    json.dump({'quando': int(time.time()), 'discos': r}, f)
os.chmod(ARQ + '.tmp', 0o644)
os.replace(ARQ + '.tmp', ARQ)
