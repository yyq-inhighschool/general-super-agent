#!/bin/bash
H=/tmp/gsa-b/dshhome
rm -rf "$H/sessions" "$H/storages"
cd /root/projects/.dsh/dshbox/bin
export DSH_HOME="$H" FAKE_API_KEY="not-a-real-key"
S=$H/sessions/--root-projects-.dsh-dshbox-bin--

echo "════ 阶段 1：mode=text → 造一个已闭合的 turn ════"
echo "text" > /tmp/gsa-b/mode
timeout 60 ./dsh --profile b "请开始任务" < /dev/null > /tmp/gsa-b/p1.log 2>&1
echo "  输出: $(head -2 /tmp/gsa-b/p1.log | tr '\n' ' ')"
SID=$(find "$H/sessions" -maxdepth 3 -name "*.zstd" | head -1 | xargs dirname | xargs basename)
echo "  会话: $SID"
node -e "
const {readFileSync}=require('fs');const {zstdDecompressSync}=require('zlib');
const t=zstdDecompressSync(readFileSync('$S/$SID/session.v4.jsonl.zstd')).toString('utf8');
const L=t.split('\n').filter(Boolean);const ty={};
for(const l of L){try{const e=JSON.parse(l);ty[e.type]=(ty[e.type]||0)+1}catch{}}
console.log('  事件'+L.length+' turn/end='+(ty['turn/end']||0)+' tool/call='+(ty['tool/call']||0));"

echo
echo "════ 阶段 2：mode=fork → 采纳会话开 turn 2，调 gsa_fork ════"
echo "fork" > /tmp/gsa-b/mode
timeout 90 ./dsh --profile b --session-id "$SID" "现在请调用 gsa_fork，turn=1" < /dev/null > /tmp/gsa-b/p2.log 2>&1
echo "  输出: $(head -3 /tmp/gsa-b/p2.log | tr '\n' ' ')"

echo
echo "════ gsa_fork 的返回 ════"
node -e "
const {readFileSync}=require('fs');const {zstdDecompressSync}=require('zlib');
const t=zstdDecompressSync(readFileSync('$S/$SID/session.v4.jsonl.zstd')).toString('utf8');
let i=0;
for(const l of t.split('\n').filter(Boolean)){
  let e; try{e=JSON.parse(l)}catch{continue}
  if(e.type==='tool/result'){
    const c=(e.data.message&&e.data.message.content||[]).map(x=>x.text).join('');
    console.log('  ['+(++i)+'] '+c.slice(0,400));
  }
}
if(!i) console.log('  （没有 tool/result）');"

echo
echo "════ 会话 ════"
find "$H/sessions" -maxdepth 3 -name "*.zstd" | while read f; do
  id=$(basename $(dirname "$f"))
  node -e "
const {readFileSync}=require('fs');const {zstdDecompressSync}=require('zlib');
const t=zstdDecompressSync(readFileSync('$f')).toString('utf8');
const L=t.split('\n').filter(Boolean);let seed=false;const ty={};
for(const l of L){try{const e=JSON.parse(l);if(e.type==='session/end-seed')seed=true;ty[e.type]=(ty[e.type]||0)+1}catch{}}
console.log('  $id  事件'+L.length+' end-seed='+seed+' turn/end='+(ty['turn/end']||0));"
done
echo "text" > /tmp/gsa-b/mode
