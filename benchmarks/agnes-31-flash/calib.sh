#!/usr/bin/env bash
# calib.sh: the GPTQ Grams of Agnes 3.1 Flash, recorded on the BF16 release over calib-corpus.jsonl, a part of the layers at a time (PARTS). The router must be down.
set -u; . "$(dirname "$0")/lib.sh"; router_down; C=$W/calib; mkdir -p $C $W/logs; chmod 777 $C  # the image runs as uid 65532
docker run --rm --entrypoint sh -v $W:$W $IMG -c "touch $C/.w && rm $C/.w" || { echo "FAILED: $C is not writable from the container"; exit 1; }
 watchdog $N
for p in ${PARTS:-0:24 24:48}; do y=$W/logs/calib-${p/:/-}.yaml
  sed -e "/vision-tower-placement/d" -e "s/max-num-seqs: 1/max-num-seqs: 4/" "$D/bf16.yaml" > $y; printf '    calib-corpus: %s\n    calib-dir: %s\n    calib-layers: "%s"\n' "$D/calib-corpus.jsonl" $C $p >> $y
  echo "== layers $p $(date +%T)"; docker rm -f $N >/dev/null 2>&1
  docker run --name $N --network host --init --ulimit memlock=-1 "${GPU[@]}" -e ROCR_VISIBLE_DEVICES=0,1 "${MNT[@]}" -v "$y:/etc/radiance/radiance.yaml:ro" $IMG --config /etc/radiance/radiance.yaml > ${y%.yaml}.log 2>&1
  grep -E "calib|^E|rror" ${y%.yaml}.log | tail -3 | cut -c1-300
  grep -qE 'cannot write|with errors|^E ' ${y%.yaml}.log && { echo "FAILED: layers $p"; exit 1; }; done
# the main layers' files (packed safetensors) to the form rad-convert reads; the experts' are in it already
python3 "$D/../glimmer-uncensored-radiance/tools/calib_st2gram.py" $C $W/gram-trunk > $W/logs/st2gram.log || { echo 'FAILED: st2gram'; exit 1; }; tail -1 $W/logs/st2gram.log; awk '{print $2}' $W/logs/st2gram.log | sort | uniq -c
# the shared expert reads the routed experts' input, which the converter looks for under the shared one's name
(cd $C; for f in gram.r*.ffn_gate_up_exps.bin; do ln -sf $f ${f/_exps/_shexp}; done)
ls $C | wc -l; du -sh $C; echo "== done $(date +%T)"
