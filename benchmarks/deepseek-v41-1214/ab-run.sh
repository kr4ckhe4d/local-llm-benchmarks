#!/usr/bin/env bash
cd "$(dirname "$0")"; export IMAGE=radiance:bf947001b56b OUT=$PWD/run-cache-ab HOOK=$PWD/hook-ab.sh
CKPT=4096 ARMS="resume-on 144,240 98304 262144" ./split-test.sh
CKPT=65536 ARMS="resume-off 144,240 98304 262144" ./split-test.sh
