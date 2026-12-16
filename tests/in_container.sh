#!/bin/sh
# Runs one scenario inside the Home Assistant image, with the repository
# mounted at /repo:  in_container.sh baseline|patched
#
# Starts a real Home Assistant with the probe integration, which reports which
# way requests to a set of targets went (see fake_servers.py), then compares
# that with what the scenario expects (see check.py).
set -eu
scenario=$1
case $scenario in baseline | patched) ;; *) echo "unknown scenario $scenario" >&2; exit 2 ;; esac

work=$(mktemp -d)
cfg=$work/config
mkdir -p "$cfg/custom_components"
cp -r /repo/tests/integrations/early /repo/tests/integrations/proxyprobe "$cfg/custom_components/"
yaml="early:
proxyprobe:
logger:
  default: warning
  logs:
    custom_components.aiohttp_proxy_env: info"
if [ "$scenario" = patched ]; then
    cp -r /repo/custom_components/aiohttp_proxy_env "$cfg/custom_components/"
    # Set up after the session exists, as in a real install.
    python3 - "$cfg/custom_components/aiohttp_proxy_env/manifest.json" <<'EOF'
import json, sys
manifest = json.load(open(sys.argv[1]))
manifest["dependencies"] = ["early"]
json.dump(manifest, open(sys.argv[1], "w"))
EOF
    yaml="$yaml
aiohttp_proxy_env:"
fi
printf '%s\n' "$yaml" > "$cfg/configuration.yaml"

# The container's own address stands for a local device reached by IP.
ip=$(python3 -c 'import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("192.0.2.1", 9)); print(s.getsockname()[0])')
case $ip in 127.*) echo "no usable container address: $ip" >&2; exit 2 ;; esac
echo "$ip plainhost host.direct.test" >> /etc/hosts

proxy=http://127.0.0.1:3128
no_proxy="localhost,.direct.test,plainhost,${ip%.*}.0/24"
export HTTP_PROXY=$proxy HTTPS_PROXY=$proxy http_proxy=$proxy https_proxy=$proxy
export NO_PROXY=$no_proxy no_proxy=$no_proxy
export PROBE_RESULTS=$work/results.json
export PROBE_TARGETS="\
external_http=http://example.test:8081/,\
external_https=https://example.test/,\
ip_not_in_no_proxy=http://192.0.2.1:8081/,\
ip_in_no_proxy_range=http://$ip:8081/,\
name_in_no_proxy_domain=http://host.direct.test:8081/,\
name_in_no_proxy=http://plainhost:8081/,\
loopback=http://127.0.0.1:8081/"
echo "NO_PROXY=$no_proxy"

python3 /repo/tests/fake_servers.py > "$work/servers.log" 2>&1 &
python3 -m homeassistant -c "$cfg" > "$work/ha.log" 2>&1 &
ha=$!
waited=0
while [ ! -s "$PROBE_RESULTS" ] && kill -0 "$ha" 2> /dev/null && [ $waited -lt 300 ]; do
    sleep 2
    waited=$((waited + 2))
done
kill "$ha" 2> /dev/null || true
wait "$ha" 2> /dev/null || true

failed=0
if grep -E 'Error during setup of component|Setup failed for' "$work/ha.log"; then
    failed=1
fi
if [ "$scenario" = patched ]; then
    if ! grep 'Proxy environment variables enabled for 1 existing' "$work/ha.log"; then
        echo "FAIL aiohttp_proxy_env did not report enabling the existing session"
        failed=1
    fi
fi
if [ ! -s "$PROBE_RESULTS" ]; then
    echo "FAIL the probe wrote no results after ${waited}s; end of the Home Assistant log:"
    tail -n 60 "$work/ha.log"
    exit 1
fi
python3 /repo/tests/check.py "$scenario" "$PROBE_RESULTS" || failed=1
if [ $failed -ne 0 ]; then
    echo "--- errors in the Home Assistant log ---"
    grep -E -A 15 'ERROR|Traceback' "$work/ha.log" | head -n 80 || true
fi
exit $failed
