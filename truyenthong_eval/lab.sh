#!/usr/bin/env bash
# Khoi dong moi truong thu nghiem OpenFlow 1.0 + POX trong WSL.
# Dung:  sudo bash lab.sh setup     -- cai dat goi can (Mininet, OVS, ...)
#        sudo bash lab.sh start     -- khoi dong OVS va copy ma nguon vao /opt/lab
#        sudo bash lab.sh check     -- kiem tra dieu kien truoc khi chay
#        sudo bash lab.sh run       -- chay thu nghiem (chi de lai pcap + json)
#        sudo bash lab.sh tshark_extract [results/<run>] -- tai chung .txt tu pcap
#        sudo bash lab.sh gen_html [results/<run>]       -- sinh html tu extracted/
#        sudo bash lab.sh fetch     -- lay ket qua ve Windows
#        sudo bash lab.sh status    -- xem trang thai
set -u

LAB=/opt/lab
POX_COMMIT=5f82461e01f8822bd7336603b361bff4ffbd2380
WINDOWS_DIR='/mnt/c/Users/Khang/Documents/..UET/5. Master/ELT 7113 - Truyen thong va mang may tinh nang cao/truyenthong_eval'

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$1"; }

setup() {
    say "Cai dat goi can"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq mininet openvswitch-switch tcpdump wireshark tshark \
        git python3 python3-pip
    echo "Xong cai dat."
}

start_ovs() {
    say "Khoi dong OVS (user space datapath)"
    # ovs-ctl la script chinh thuc cua goi openvswitch; chay lai bao loi an toan.
    /usr/share/openvswitch/scripts/ovs-ctl start --system-id=random
    sleep 1
    ovs-vsctl show >/dev/null 2>&1 || {
        echo "OVS khong len duoc. Thu chay lai hoac xem /var/log/openvswitch/" >&2
        return 1
    }
    echo "OVS dang chay:"
    ovs-vsctl show | head -4
}

sync_sources() {
    say "Dong bo ma nguon vao $LAB"
    mkdir -p "$LAB"
    if [ -d "$WINDOWS_DIR/pox" ]; then
        rm -rf "$LAB/pox"
        cp -r "$WINDOWS_DIR/pox" "$LAB/pox"
        cp "$WINDOWS_DIR/run_simulation.py" "$WINDOWS_DIR/topology_sdn.py" "$LAB/"
        for extra in stages.py extract_results.py gen_html_report.py \
                     POX_description.template.html; do
            [ -f "$WINDOWS_DIR/$extra" ] && cp "$WINDOWS_DIR/$extra" "$LAB/"
        done
    else
        echo "Khong tim thay ma nguon tren Windows, se tai POX truc tiep."
        [ -d "$LAB/pox" ] || git clone --quiet https://github.com/noxrepo/pox.git "$LAB/pox"
    fi
    git -C "$LAB/pox" checkout --quiet "$POX_COMMIT"
    echo "POX commit: $(git -C "$LAB/pox" rev-parse HEAD)"
}

prepare() {
    start_ovs || return 1
    sync_sources
}

run() {
    prepare || return 1
    say "Chay thu nghiem"
    cd "$LAB" || return 1
    python3 run_simulation.py
}

fetch() {
    say "Lay ket qua ve Windows"
    latest=$(ls -1dt "$LAB"/results/*/ 2>/dev/null | head -1)
    if [ -z "$latest" ]; then
        echo "Chua co ket qua nao trong $LAB/results" >&2
        return 1
    fi
    mkdir -p "$WINDOWS_DIR/results"
    cp -r "$latest" "$WINDOWS_DIR/results/"
    echo "Da copy $(basename "$latest") ve Windows."
}

status() {
    say "Trang thai"
    echo "OVS:   $(ps -C ovs-vswitchd -o comm= 2>/dev/null | head -1 || echo 'chua chay')"
    echo "Bridge: $(ovs-vsctl list-br 2>/dev/null | tr '\n' ' ')"
    echo "Lab:   $LAB"
    ls -1dt "$LAB"/results/*/ 2>/dev/null | head -3
}

latest_run() {
    # run moi nhat: uu tien thu muc WSL, neu khong co thi thu muc Windows
    latest=$(ls -1dt "$LAB"/results/*/ 2>/dev/null | head -1)
    if [ -n "$latest" ] && [ -f "${latest%/}/summary.json" ]; then
        printf '%s' "${latest%/}"
        return 0
    fi
    latest=$(ls -1dt "$WINDOWS_DIR"/results/*/ 2>/dev/null | head -1)
    if [ -n "$latest" ] && [ -f "${latest%/}/summary.json" ]; then
        printf '%s' "${latest%/}"
        return 0
    fi
    return 1
}

tshark_extract() {
    run_dir="${2:-$(latest_run || true)}"
    if [ -z "$run_dir" ]; then
        echo "Khong tim thay run nao co summary.json. Dung: $0 tshark_extract results/<run>" >&2
        return 1
    fi
    say "Tai chung .txt tu pcap bang tshark: $run_dir"
    if [ -x /usr/bin/tshark ] || command -v tshark >/dev/null 2>&1; then
        python3 extract_results.py --run "$run_dir"
    else
        # WSL thuong khong co tshark; dung tshark portable ben Windows
        ws_tshark="$WINDOWS_DIR/tools/wsp/App/Wireshark/tshark.exe"
        if [ -f "$ws_tshark" ]; then
            python3 extract_results.py --run "$run_dir" --tshark "$ws_tshark"
        else
            echo "Khong co tshark. Chay: sudo bash lab.sh setup" >&2
            return 1
        fi
    fi
}

gen_html() {
    run_dir="${2:-$(latest_run || true)}"
    if [ -z "$run_dir" ]; then
        echo "Khong tim thay run nao. Dung: $0 gen_html results/<run>" >&2
        return 1
    fi
    if [ ! -d "$run_dir/extracted" ]; then
        echo "Chua co $run_dir/extracted. Chay: bash lab.sh tshark_extract truoc." >&2
        return 1
    fi
    say "Sinh html tu $run_dir/extracted"
    python3 gen_html_report.py --log_dir "$run_dir"
    # html duoc ghi canh script (trong $LAB khi chay trong WSL) — copy ve Windows
    say "Copy html ve Windows"
    cp -f "$LAB/POX_interation.html" "$LAB/POX_description.html" "$WINDOWS_DIR/"
}

case "${1:-}" in
    setup) setup ;;
    start) prepare ;;
    check) prepare && cd "$LAB" && python3 run_simulation.py --check ;;
    run)   run ;;
    tshark_extract) tshark_extract ;;
    gen_html) gen_html ;;
    fetch) fetch ;;
    status) status ;;
    *)
        echo "Dung: $0 {setup|start|check|run|tshark_extract|gen_html|fetch|status}" >&2
        exit 1
        ;;
esac
