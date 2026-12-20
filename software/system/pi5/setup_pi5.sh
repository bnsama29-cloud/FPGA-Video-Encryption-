#!/usr/bin/env bash
# Raspberry Pi 5 for the journal experiments (software/system/pi5/README.md has the why and the wiring).
#
#   bash setup_pi5.sh                                  # packages + repo + venv (needs internet once)
#   bash setup_pi5.sh --eth 192.168.2.1                # + static address on eth0 for the PYNQ-Z2 cable
#   bash setup_pi5.sh --hotspot FPGA-LINK secret123    # + Wi-Fi access point on wlan0 (laptop joins it)
#   bash setup_pi5.sh --time-server                    # + chrony serves time to the board and the laptop
#   bash setup_pi5.sh --eth 192.168.2.1 --hotspot FPGA-LINK secret123 --time-server   # all of it
#
# Environment: REPO (default the team repo), BRANCH (default journal-version), DIR (default ~/fpga_journal).
# Raspberry Pi OS Bookworm (64-bit) with NetworkManager (the default since Bookworm). Safe to run again.
set -euo pipefail
REPO=${REPO:-https://github.com/bnsama29-cloud/FPGA-Video-Encryption-.git}
BRANCH=${BRANCH:-journal-version}
DIR=${DIR:-$HOME/fpga_journal}
ETH_IP="" ; SSID="" ; PASS="" ; TIME_SERVER=0 ; BAND=a
while [ $# -gt 0 ]; do
  case "$1" in
    --eth) ETH_IP="$2"; shift 2 ;;
    --hotspot) SSID="$2"; PASS="$3"; shift 3 ;;
    --band) BAND="$2"; shift 2 ;;              # a = 5 GHz (default), bg = 2.4 GHz
    --time-server) TIME_SERVER=1; shift ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done

echo "== packages"
sudo apt-get update -q
sudo apt-get install -y -q git python3-venv python3-dev build-essential chrony iproute2 iperf3

echo "== repo $REPO ($BRANCH) -> $DIR"
if [ -d "$DIR/.git" ]; then
  git -C "$DIR" fetch -q origin "$BRANCH" && git -C "$DIR" checkout -q "$BRANCH" && git -C "$DIR" pull -q --ff-only
else
  git clone -q -b "$BRANCH" "$REPO" "$DIR"
fi
cd "$DIR"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
# the link, the model and the experiments; the RTL test tools (cocotb) are not needed on the Pi
grep -v -E '^(cocotb|cocotbext)' requirements.txt > /tmp/req_pi5.txt
.venv/bin/pip install -q -r /tmp/req_pi5.txt
.venv/bin/python -c "import link, model; from link import fastrx; print('packages ok, C receiver:', fastrx.available())"

if [ -n "$ETH_IP" ]; then
  echo "== eth0 = $ETH_IP/24 (cable to the PYNQ-Z2 at 192.168.2.99)"
  sudo nmcli con delete board-link >/dev/null 2>&1 || true
  sudo nmcli con add type ethernet ifname eth0 con-name board-link ipv4.method manual \
       ipv4.addresses "$ETH_IP/24" ipv6.method ignore >/dev/null
  sudo nmcli con up board-link >/dev/null
  # forward between the cable and Wi-Fi so the board's telemetry and set_board_clock reach the laptop
  echo 'net.ipv4.ip_forward=1' | sudo tee /etc/sysctl.d/90-fpga-link.conf >/dev/null
  sudo sysctl -q -p /etc/sysctl.d/90-fpga-link.conf
fi

if [ -n "$SSID" ]; then
  echo "== Wi-Fi access point '$SSID' on wlan0 (band $BAND); the Pi is 10.42.0.1"
  sudo nmcli con delete fpga-hotspot >/dev/null 2>&1 || true
  sudo nmcli dev wifi hotspot ifname wlan0 con-name fpga-hotspot ssid "$SSID" band "$BAND" password "$PASS" >/dev/null
  sudo nmcli con modify fpga-hotspot connection.autoconnect yes
fi

if [ "$TIME_SERVER" = 1 ]; then
  echo "== chrony time server for 192.168.2.0/24 and 10.42.0.0/24"
  sudo tee /etc/chrony/conf.d/fpga-link.conf >/dev/null <<CONF
# serve time to the PYNQ-Z2 and the laptop even with no internet (local clock, stratum 8)
allow 192.168.2.0/24
allow 10.42.0.0/24
local stratum 8
CONF
  sudo systemctl restart chrony
fi

echo
echo "done. Next: software/system/pi5/README.md (routes on the board and the laptop, then the experiments)."
