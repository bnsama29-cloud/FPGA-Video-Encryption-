# software/system/pi5/: the Raspberry Pi 5 in the journal experiments

The Pi 5 (4 x Cortex-A76 at 2.4 GHz, ARMv8 crypto instructions, Gigabit Ethernet, dual-band Wi-Fi) adds
no new hardware to the design. It plays five roles that a reviewer would otherwise ask about:

| Role | What it shows | Script |
|---|---|---|
| Attacker in the middle | attacks from a third machine on a real network, not a process on the receiver laptop | `link.channel` on the Pi (`--attacker <PI IP>` in scenario.py, repeat_runs.py, network_sweep.py, soak.py) |
| Wi-Fi access point | detection and false alarms on real Wi-Fi, with and without added loss | `setup_pi5.sh --hotspot`, `netem.sh`, `network_sweep.py --netem-label` |
| Modern ARM baseline | our C encoder on a 2023 ARM core next to the FPGA (the A9 on the Zynq is from 2012) | `system.arm.arm_baseline --threads 1 2 4` |
| Edge receiver | how many cameras a 60-euro receiver verifies and decodes | `experiments/receiver_capacity.py --label pi5 --threads 4` |
| Time server | one clock for the 24 h soak (and for the authenticated capture time later) | `setup_pi5.sh --time-server` |

| File | Purpose |
|---|---|
| `setup_pi5.sh` | packages, repo clone, venv; optional static eth0, Wi-Fi hotspot, chrony time server |
| `netem.sh` | add / show / clear loss, delay, jitter, reordering on an interface (Linux tc netem) |

## 1. Set up (once, with internet on the Pi)

```bash
# until the journal PR is merged upstream, take the fork's branch:
export REPO=https://github.com/vij-ship-it/FPGA-Video-Encryption-.git BRANCH=journal-version
curl -sO https://raw.githubusercontent.com/vij-ship-it/FPGA-Video-Encryption-/journal-version/software/system/pi5/setup_pi5.sh
bash setup_pi5.sh --eth 192.168.2.1 --hotspot FPGA-LINK <a password of 8+ characters> --time-server
```

The Pi keeps its Wi-Fi client connection until the hotspot starts; after that it has no internet (fine: every
package is installed). Run `bash setup_pi5.sh` again later with internet to update the repo.

## 2. Wiring for the attacker / access-point runs

```
PYNQ-Z2 192.168.2.99 --Ethernet cable-- eth0 192.168.2.1 [Pi 5] wlan0 10.42.0.1 ~~Wi-Fi FPGA-LINK~~ laptop 10.42.0.x
```

The video goes board -> Pi (channel node = attacker) -> laptop (receiver); feedback the other way. The board's
telemetry and `set_board_clock.py` go straight to the laptop, so both sides need one route through the Pi:

```bash
# on the board (ssh xilinx@192.168.2.99 from the Pi, or over the laptop once the route exists)
sudo ip route add 10.42.0.0/24 via 192.168.2.1
```
```bat
:: on the Windows laptop, in an administrator Command Prompt, after joining FPGA-LINK
route add 192.168.2.0 mask 255.255.255.0 10.42.0.1
ping 192.168.2.99
```

Then on the laptop, as on the board day: `py software\scripts\set_board_clock.py`. The scenario scripts print the
exact command for the attacker machine; on the Pi type it with `.venv/bin/python -m link.channel ...` instead
of `py -m link.channel ...`, from `~/fpga_journal`.

## 3. Time for the 24 h soak

The board has no battery clock and drifts by seconds per day, which would show up as latency drift. With
`--time-server` the Pi serves time. On the board, if `timedatectl` exists:

```bash
sudo sed -i 's/^#\?NTP=.*/NTP=192.168.2.1/' /etc/systemd/timesyncd.conf
sudo timedatectl set-ntp true && sleep 10 && timedatectl timesync-status
```

If the board image has no timesyncd, re-run `py software\scripts\set_board_clock.py` on the laptop every few
hours during the soak (the link keeps running) and note the times; `set_board_clock.py --check` prints the drift.
The laptop can also take time from the Pi: `w32tm /config /manualpeerlist:10.42.0.1 /syncfromflags:manual /update`
(administrator), then `w32tm /resync`.

## 4. Experiments on the Pi itself

```bash
cd ~/fpga_journal && source .venv/bin/activate
python -m system.arm.arm_baseline --sizes 320x240 640x480 1280x720 --threads 1 2 4 --out sim_out/pi5
python experiments/receiver_capacity.py --sizes 320x240 640x480 1280x720 --modes 2 5 --threads 4 --label pi5
vcgencmd measure_temp; vcgencmd get_throttled        # note both before and after (0x0 = never throttled)
```

`vcgencmd pmic_read_adc` prints the Pi's own rail currents; treat them as rough, not as a power meter.
Copy `sim_out/` back with `scp -r` or a USB stick; results go into git through `save_board_day.py` style
folders on the laptop (see docs/JOURNAL_SEMESTER.md).

## 5. Real impairment with netem

```bash
sudo bash software/system/pi5/netem.sh wlan0 set "loss 5% delay 20ms 10ms"
#   laptop: py experiments\network_sweep.py --external-sender 192.168.2.99 --attacker 10.42.0.1 --netem-label netem_loss5_jit10
sudo bash software/system/pi5/netem.sh wlan0 clear
```
