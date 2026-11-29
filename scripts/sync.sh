#!/data/data/com.termux/files/usr/bin/bash
cd ~/eczane-tmp || exit 1
git pull --rebase -q origin main
python scripts/sync.py || exit 1
git add data
if ! git diff --cached --quiet; then
  git -c user.name="termux" -c user.email="termux@localhost" commit -qm "nöbet verisi güncellendi"
  git push -q origin main && echo "Yayınlandı $(date)"
fi
