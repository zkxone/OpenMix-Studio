python -m PyInstaller -y --clean --windowed --onedir --name OpenMix --collect-data librosa --hidden-import librosa.filters --hidden-import librosa.core.convert --hidden-import librosa.core.notation --hidden-import librosa.core.intervals --exclude-module sklearn --exclude-module matplotlib --exclude-module IPython --exclude-module tkinter --exclude-module pandas launcher.py
if ($LASTEXITCODE) {throw 'PyInstaller failed'}
python notices.py
if ($LASTEXITCODE) {throw 'Notice collection failed'}
