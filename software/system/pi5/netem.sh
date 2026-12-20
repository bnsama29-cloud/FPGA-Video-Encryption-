#!/usr/bin/env bash
# Real network impairment on the Raspberry Pi 5 (Linux tc netem) for experiments/network_sweep.py --netem-label.
#
#   sudo bash netem.sh wlan0 set "loss 5% delay 20ms 10ms"     # 5 % loss, 20 ms delay with 10 ms jitter
#   sudo bash netem.sh wlan0 set "loss 2% reorder 5% delay 10ms"
#   sudo bash netem.sh wlan0 show
#   sudo bash netem.sh wlan0 clear                             # ALWAYS clear after the run
#
# netem acts on packets LEAVING the interface: on wlan0 that is the video from the Pi (attacker/relay) to the
# laptop. Put it on eth0 too to impair the feedback towards the board. Arguments are tc-netem's own syntax.
set -euo pipefail
IF=${1:?interface, e.g. wlan0}
CMD=${2:-show}
case "$CMD" in
  set)   tc qdisc replace dev "$IF" root netem ${3:?netem arguments in quotes}; tc qdisc show dev "$IF" ;;
  clear) tc qdisc del dev "$IF" root 2>/dev/null || true; tc qdisc show dev "$IF" ;;
  show)  tc qdisc show dev "$IF" ;;
  *) echo "usage: netem.sh IFACE set \"ARGS\" | clear | show"; exit 2 ;;
esac
