# PythonAnywhere ga joylash qo'llanmasi

Hamma joyda `USERNAME` o'rniga o'zingizning PythonAnywhere loginingizni yozing.

## 1. Faylni yuklab, arxivdan ochish
1. [pythonanywhere.com](https://www.pythonanywhere.com/) ga kiring (akkaunt bo'lmasa bepul **Beginner** oching; parol kamida 12 ta belgi bo'lishi kerak).
2. Yuqoridan **Files → Upload a file** ni bosing va `pythonanywhere_deploy.zip` faylini yuklang.
3. **Consoles → Bash** ni ochib quyidagini bajaring:

```bash
rm -rf ~/mysite
unzip ~/pythonanywhere_deploy.zip -d ~/mysite
```

## 2. Virtualenv yaratib, kutubxonalarni o'rnatish
Shu Bash konsolning o'zida:

```bash
cd ~/mysite
mkvirtualenv --python=/usr/bin/python3.12 mysite-venv
pip install -r requirements.txt
```

*(Agar `python3.12` topilmasa, `python3.10` yoki `python3.11` yozing.)*

## 3. Web ilovani sozlash
1. Yuqoridan **Web → Add a new web app** ni bosing.
2. **Manual configuration** → Python versiyasi (**Python 3.12**, yuqoridagi bilan bir xil) → **Next**.
3. **Virtualenv** bo'limida yo'lni kiriting:
   `/home/USERNAME/.virtualenvs/mysite-venv`
4. **Static files** bo'limida qo'shing:
   - URL: `/static/`
   - Directory: `/home/USERNAME/mysite/static`
5. **Code → WSGI configuration file** (`/var/www/USERNAME_pythonanywhere_com_wsgi.py`) ni ochib, ichidagini tozalab quyidagini yozing va **Save** bosing:

```python
import os
import sys

path = '/home/USERNAME/mysite'
if path not in sys.path:
    sys.path.insert(0, path)

os.environ['SECRET_KEY'] = 'bu-yerga-uzun-maxfiy-kalit-yozing'
os.environ['DATABASE_PATH'] = '/home/USERNAME/mysite/example.db'
os.environ['UPLOAD_FOLDER'] = '/home/USERNAME/mysite/static/uploads'

from add import app as application
```

6. Yuqoriga chiqib yashil **Reload USERNAME.pythonanywhere.com** tugmasini bosing.

Tayyor! Saytingiz `https://USERNAME.pythonanywhere.com` manzilida ishlaydi (`/health` -> `{"status": "ok"}`).
*(Kirgandan so'ng admin parolini `/admin/password` orqali almashtirishni unutmang.)*
