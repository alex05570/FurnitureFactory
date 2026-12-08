"""
Запуск экспорта из открытого Blender (альтернатива blender_watcher.bat).

В Blender: вкладка Scripting → Python Console:
    exec(open(r"<путь>\\tools\\blender_export\\gui_runner.py", encoding="utf-8").read())

Фоновый поток следит за файлом queue.txt (строки: ALL или код модели, например Sofa_01)
и для каждой модели запускает отдельный процесс Blender в фоне:
    blender -b --factory-startup source_blend/<CAT>/<Code>.blend -P export_glb.py -- <Code> <id> models/<id>
Интерфейс Blender при этом остаётся отзывчивым. Исходные .blend не изменяются.
Остановить: создать файл stop.txt.
"""
import os
import subprocess
import threading
import time

import bpy



def _runner(here, blender):
    proj = os.path.abspath(os.path.join(here, '..', '..'))
    logs = os.path.join(here, 'logs')
    os.makedirs(logs, exist_ok=True)
    models = []
    with open(os.path.join(here, 'models.txt'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                models.append(line.split())

    def alive(state):
        with open(os.path.join(logs, 'watcher_alive.txt'), 'w', encoding='utf-8') as f:
            f.write(f'{state} {time.strftime("%Y-%m-%d %H:%M:%S")}\n')

    alive('WATCHER_ALIVE v2')
    while True:
        if os.path.exists(os.path.join(here, 'stop.txt')):
            os.remove(os.path.join(here, 'stop.txt'))
            alive('STOPPED')
            return
        q = os.path.join(here, 'queue.txt')
        if os.path.exists(q):
            run = q.replace('queue.txt', 'queue_running.txt')
            os.replace(q, run)
            with open(run, encoding='utf-8') as f:
                jobs = [l.strip() for l in f if l.strip()]
            os.remove(run)
            done_flag = os.path.join(logs, 'export_done.txt')
            if os.path.exists(done_flag):
                os.remove(done_flag)
            with open(os.path.join(logs, 'progress.txt'), 'a', encoding='utf-8') as prog:
                prog.write(f'START {time.strftime("%H:%M:%S")} {jobs}\n')
            for job in jobs:
                if job.upper().startswith('VERIFY'):
                    # визуальная проверка: VERIFY [id ...] → logs/verify/<id>_start.png, _mid.png
                    ids = job.split()[1:]
                    cmd = [blender, '-b', '--factory-startup', '-P', os.path.join(here, 'verify_render.py'), '--',
                           os.path.join(proj, 'models'), os.path.join(logs, 'verify')] + ids
                    with open(os.path.join(logs, 'verify.log'), 'w', encoding='utf-8', errors='replace') as lf:
                        rc = subprocess.call(cmd, stdout=lf, stderr=subprocess.STDOUT,
                                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                    with open(os.path.join(logs, 'progress.txt'), 'a', encoding='utf-8') as prog:
                        prog.write(f'VERIFY finished rc={rc} {time.strftime("%H:%M:%S")}\n')
                    continue
                for code, pid, cat in models:
                    if job.upper() != 'ALL' and job.lower() != code.lower():
                        continue
                    alive(f'RUNNING {code}')
                    with open(os.path.join(logs, 'progress.txt'), 'a', encoding='utf-8') as prog:
                        prog.write(f'{code} started {time.strftime("%H:%M:%S")}\n')
                    cmd = [blender, '-b', '--factory-startup',
                           os.path.join(proj, 'source_blend', cat, f'{code}.blend'),
                           '-P', os.path.join(here, 'export_glb.py'), '--',
                           code, pid, os.path.join(proj, 'models', pid)]
                    with open(os.path.join(logs, f'{code}.log'), 'w', encoding='utf-8', errors='replace') as lf:
                        rc = subprocess.call(cmd, stdout=lf, stderr=subprocess.STDOUT,
                                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                    with open(os.path.join(logs, 'progress.txt'), 'a', encoding='utf-8') as prog:
                        prog.write(f'{code} finished rc={rc} {time.strftime("%H:%M:%S")}\n')
            with open(done_flag, 'w', encoding='utf-8') as f:
                f.write(f'DONE {time.strftime("%Y-%m-%d %H:%M:%S")} {jobs}\n')
            alive('IDLE')
        time.sleep(3)


_here = os.path.join(os.path.expanduser('~'), 'Desktop', 'Папка', 'FurnitureFactory', 'FurnitureFactory', 'tools', 'blender_export')
if not os.path.isdir(_here):
    raise SystemExit('Не найдена папка ' + _here)
_t = threading.Thread(target=_runner, args=(_here, bpy.app.binary_path), daemon=True, name='ff_export_runner')
_t.start()
print('Экспорт-раннер запущен:', _here)
