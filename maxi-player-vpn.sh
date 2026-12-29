#!/bin/bash
set -e

WG_CONF="/etc/wireguard/wg0.conf"
NS="vpn_ns"
APP_DIR="/home/boy/maxi-player"
ENV_FILE="/home/boy/.cache/maxi_player_user_env.sh"

cleanup() {
    ip netns delete "${NS}" 2>/dev/null || true
    ip link delete dev wg0 2>/dev/null || true
    rm -rf "/etc/netns/${NS}" "${ENV_FILE}" 2>/dev/null || true
}
trap cleanup EXIT

cleanup

ip netns add "${NS}"
ip -n "${NS}" link set lo up

mkdir -p "/etc/netns/${NS}"
WG_DNS=$(grep -i '^DNS' "${WG_CONF}" | cut -d'=' -f2 | tr -d ' ' | cut -d',' -f1)
echo "nameserver ${WG_DNS:-1.1.1.1}" > "/etc/netns/${NS}/resolv.conf"

ip link add dev wg0 type wireguard
ip link set wg0 netns "${NS}"
ip netns exec "${NS}" wg setconf wg0 <(wg-quick strip "${WG_CONF}")

WG_ADDR=$(grep -i '^Address' "${WG_CONF}" | cut -d'=' -f2 | tr -d ' ')
for addr in ${WG_ADDR//,/ }; do
    ip -n "${NS}" addr add "${addr}" dev wg0
done

ip -n "${NS}" link set dev wg0 mtu 1420 up
ip -n "${NS}" route add default dev wg0

# Запускаємо плеєр у просторі VPN зі збереженим середовищем графіки та звуку користувача boy
ip netns exec "${NS}" runuser -u boy -- bash -c "
    source '${ENV_FILE}' 2>/dev/null || true
    cd '${APP_DIR}' && exec '${APP_DIR}/.venv/bin/python' '${APP_DIR}/main.py'
"
