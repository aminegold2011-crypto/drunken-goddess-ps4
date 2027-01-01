#!/bin/sh
# SSH into a Windows RDP machine using the phone agent key.
# Usage: rdp-ssh.sh <user@ip> <port> [command...]
if [ $# -lt 2 ]; then
  echo "usage: $0 <user@ip> <port> [command...]" >&2
  exit 2
fi
target="$1"
port="$2"
shift 2
exec /var/jb/usr/bin/ssh \
  -i /var/jb/var/mobile/.ssh/rdp_agent_ed25519 \
  -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=no \
  -o UserKnownHostsFile=/dev/null \
  -o ConnectTimeout=15 \
  -p "$port" "$target" "$@"
