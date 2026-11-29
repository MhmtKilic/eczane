#!/data/data/com.termux/files/usr/bin/bash
cd ~/eczane-tmp || exit 1
git pull --rebase -q origin main
python scripts/nobet.py || exit 0
if ! git diff --quiet -- data.json; then
  git add data.json
  git -c user.name="termux" -c user.email="termux@localhost" commit -qm "nöbetçi listesi güncellendi"
  git push -q origin main && echo "Yayınlandı."
fi
