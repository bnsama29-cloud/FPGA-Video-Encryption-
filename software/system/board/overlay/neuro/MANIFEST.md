# Paper-2 overlay (event-camera encryptor) for the PYNQ-Z2

Built on 14 Dec 2026 by `hardware/vivado/neuro/run_vivado_neuro.py --steps bd parse` (Vivado 2026.1) from commit
dc4acaa. No file under `hardware/rtl/`, `hardware/vivado/neuro/` or `software/system/board/neuro/` changed between
dc4acaa and the commit that adds this file, so the image matches the current RTL.

| File | SHA-256 |
|---|---|
| nv.bit | ded10cb84532d6b1e117489072e84703b6348e1f1a744a9231bd73012ccc80ad |
| nv.hwh | 65da3f16c2137a926ed561f4d31b9a570806c5958fdb9009649b1605aa803acb |

Post-route at 100 MHz, U = 2: WNS +0.382 ns (`timing.txt`); `utilization.txt` and `power.txt` are Vivado's reports
of the same run. The folder is ignored by `.gitignore` (`overlay/*/`); these files were added with `git add -f` so a
fresh clone can run the board test without Vivado. Rebuild instead with the command above if the RTL changes.
