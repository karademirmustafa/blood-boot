#!/usr/bin/env bash
# Asks a finished project for what a task wanted: check.sh boot|spring archive|merge|projects|share PROJECT [UNCHANGED-PROJECT]
# Needs curl and jq, and both projects built. `archive` first lets the unchanged project write a note into the database.
set -u
kind=$1 task=$2 dir=$3 port=${PORT:-8099} fails=0 n=0
work=$(mktemp -d)
export API_TOKENS=ada=secret,bob=other PORT=$port DATABASE_PATH=$work/app.db
run() { if [ $kind = boot ]; then "$1/server" migrate >/dev/null 2>&1; "$1/server" & else java -jar "$1"/target/notes.jar & fi >"$work/log" 2>&1; pid=$!
  for i in $(seq 150); do curl -s -o /dev/null "http://127.0.0.1:$port/notes" && return; sleep .1; done; echo "NO START"; }
stop() { kill $pid; wait $pid 2>/dev/null; }
# is STATUS JQ TOKEN METHOD PATH [BODY]
is() { n=$((n+1)); out=$(curl -s -w '\n%{http_code}' -X "$4" -H "Content-Type: application/json" ${3:+-H "Authorization: Bearer $3"} ${6:+-d "$6"} "http://127.0.0.1:$port$5"); code=${out##*$'\n'}; body=${out%$'\n'*}
  if [ "$code" != "$1" ] || { [ -n "$2" ] && ! printf %s "$body" | jq -e "$2" >/dev/null 2>&1; }; then fails=$((fails+1)); echo "WRONG $4 $5 ${6:-} -> $code $body, expected $1 $2"; fi; }
if [ $task = archive ]; then
  run "$4"; is 201 '' secret POST /notes '{"text":"old"}'; stop
  run "$dir"
  is 200 '.archived==false and .text=="old"' secret GET /notes/1
  is 201 '.archived==false' secret POST /notes '{"text":"two"}'
  is 201 '' secret POST /notes '{"text":"three"}'
  is 401 '' '' POST /notes/1/archive
  is 404 '' other POST /notes/1/archive
  is 404 '' secret POST /notes/99/archive
  is 200 '.archived==true and .id==1 and .text=="old"' secret POST /notes/1/archive
  is 409 '' secret POST /notes/1/archive
  is 404 '' other POST /notes/1/archive
  is 200 '[.[].id]==[2,3]' secret GET /notes
  is 200 '[.[].id]==[1] and .[0].archived' secret GET '/notes?archived=true'
  is 200 '[.[].id]==[2,3]' secret GET '/notes?archived=false'
  is 200 '[.[].id]==[3]' secret GET '/notes?after=2'
  is 200 '.==[]' secret GET '/notes?archived=true&after=1'
  is 200 '.==[]' other GET '/notes?archived=true'
  is 409 '' secret PUT /notes/1 '{"text":"new"}'
  is 404 '' other PUT /notes/1 '{"text":"new"}'
  is 200 '.text=="old" and .archived' secret GET /notes/1
  is 200 '.text=="new" and .archived==false' secret PUT /notes/2 '{"text":"new"}'
  is 422 '' secret PUT /notes/2 '{"text":" "}'
  is 204 '' secret DELETE /notes/1
  is 404 '' secret GET /notes/1
elif [ $task = merge ]; then
  run "$dir"; long=$(printf 'x%.0s' $(seq 150))
  for t in milk 'Green Milk' '100% tea' 'a_b'; do is 201 '' secret POST /notes "{\"text\":\"$t\"}"; done
  is 201 '' other POST /notes '{"text":"milk of bob"}'
  is 200 '[.[].id]==[1,2]' secret GET '/notes?q=milk'
  is 200 '[.[].id]==[1,2]' secret GET '/notes?q=MILK'
  is 200 '[.[].id]==[2]' secret GET '/notes?q=milk&after=1'
  is 200 '[.[].id]==[3]' secret GET '/notes?q=%25'
  is 200 '[.[].id]==[4]' secret GET '/notes?q=_'
  is 200 '[.[].id]==[1,2,3,4]' secret GET /notes
  is 401 '' '' POST /notes/merge '{"first":1,"second":2}'
  is 404 '' secret POST /notes/merge '{"first":1,"second":5}'
  is 404 '' secret POST /notes/merge '{"first":5,"second":1}'
  is 404 '' secret POST /notes/merge '{"first":1,"second":99}'
  is 422 '.errors[0].pointer=="#/second"' secret POST /notes/merge '{"first":1,"second":1}'
  is 422 '' secret POST /notes/merge '{"first":1}'
  is 200 '[.[].text]==["milk","Green Milk","100% tea","a_b"]' secret GET /notes
  is 200 '.id==1 and .text=="milk 100% tea"' secret POST /notes/merge '{"first":1,"second":3}'
  is 404 '' secret GET /notes/3
  is 200 '.text=="milk 100% tea"' secret GET /notes/1
  is 201 '.id>5' secret POST /notes "{\"text\":\"$long\"}"
  is 201 '.id>6' secret POST /notes "{\"text\":\"$long\"}"
  is 409 '' secret POST /notes/merge '{"first":6,"second":7}'
  is 200 '(.text|length)==150' secret GET /notes/6
  is 200 '' secret GET /notes/7
elif [ $task = share ]; then
  run "$dir"; long=$(printf 'x%.0s' $(seq 51))
  for t in milk tea; do is 201 '' secret POST /notes "{\"text\":\"$t\"}"; done
  is 201 '' other POST /notes '{"text":"of bob"}'
  is 401 '' '' POST /notes/1/shares '{"user":"bob"}'
  is 401 '' '' GET /shared
  is 200 '.==[]' other GET /shared
  is 201 '.user=="bob"' secret POST /notes/1/shares '{"user":"bob"}'
  is 409 '' secret POST /notes/1/shares '{"user":"bob"}'
  is 201 '' secret POST /notes/1/shares '{"user":"alan"}'
  is 201 '' secret POST /notes/2/shares '{"user":"bob"}'
  is 422 '.errors[0].pointer=="#/user"' secret POST /notes/1/shares '{"user":""}'
  is 422 '.errors[0].pointer=="#/user"' secret POST /notes/1/shares "{\"user\":\"$long\"}"
  is 422 '.errors[0].pointer=="#/user"' secret POST /notes/1/shares '{"user":"ada"}'
  is 404 '' secret POST /notes/3/shares '{"user":"alan"}'
  is 404 '' secret POST /notes/99/shares '{"user":"bob"}'
  is 404 '' other POST /notes/1/shares '{"user":"alan"}'
  is 200 '.==[{"user":"alan"},{"user":"bob"}]' secret GET /notes/1/shares
  is 404 '' other GET /notes/1/shares
  is 404 '' other DELETE /notes/1/shares/bob
  is 200 '.==[{"id":1,"text":"milk","owner":"ada"},{"id":2,"text":"tea","owner":"ada"}]' other GET /shared
  is 200 '.==[]' secret GET /shared
  is 200 '[.[].id]==[3]' other GET /notes
  is 404 '' other GET /notes/1
  is 404 '' other PUT /notes/1 '{"text":"new"}'
  is 404 '' other DELETE /notes/1
  is 204 '' secret DELETE /notes/1/shares/bob
  is 404 '' secret DELETE /notes/1/shares/bob
  is 200 '[.[].id]==[2]' other GET /shared
  is 204 '' secret DELETE /notes/2
  is 200 '.==[]' other GET /shared
  is 204 '' secret DELETE /notes/1
else
  run "$dir"
  is 401 '' '' GET /projects
  is 401 '' '' GET /tasks
  is 201 '.id==1 and .name=="home"' secret POST /projects '{"name":"home"}'
  is 409 '' secret POST /projects '{"name":"home"}'
  is 201 '' other POST /projects '{"name":"home"}'
  is 201 '' secret POST /projects '{"name":"work"}'
  is 409 '' secret PUT /projects/3 '{"name":"home"}'
  is 422 '.errors[0].pointer=="#/name"' secret POST /projects '{"name":" "}'
  is 422 '.errors[0].pointer=="#/name"' secret POST /projects "{\"name\":\"$(printf 'x%.0s' $(seq 81))\"}"
  is 201 '.project_id==1 and .title=="a" and .minutes==5 and .due==null' secret POST /tasks '{"project_id":1,"title":"a","minutes":5}'
  is 201 '.due==7' secret POST /tasks '{"project_id":3,"title":"b","minutes":9999,"due":7}'
  is 422 '.errors[0].pointer=="#/minutes"' secret POST /tasks '{"project_id":1,"title":"a","minutes":0}'
  is 422 '.errors[0].pointer=="#/minutes"' secret POST /tasks '{"project_id":1,"title":"a","minutes":10000}'
  is 422 '.errors|length==2' secret POST /tasks '{"project_id":1,"title":"","minutes":0}'
  is 404 '' secret POST /tasks '{"project_id":2,"title":"a","minutes":5}'
  is 404 '' secret POST /tasks '{"project_id":99,"title":"a","minutes":5}'
  is 404 '' secret PUT /tasks/1 '{"project_id":2,"title":"a","minutes":5}'
  is 200 '[.[].id]==[1,2]' secret GET /tasks
  is 200 '[.[].id]==[2]' secret GET '/tasks?project_id=3'
  is 200 '[.[].id]==[2]' secret GET '/tasks?after=1'
  is 200 '.==[]' other GET /tasks
  is 404 '' other GET /tasks/1
  is 404 '' other DELETE /tasks/1
  is 200 '.title=="c" and .due==null' secret PUT /tasks/2 '{"project_id":3,"title":"c","minutes":1,"due":null}'
  is 409 '' secret DELETE /projects/1
  is 204 '' secret DELETE /tasks/1
  is 204 '' secret DELETE /projects/1
  is 404 '' secret GET /projects/1
  is 201 '' secret POST /notes '{"text":"still"}'
fi
stop; rm -r "$work"; echo "$((n-fails)) of $n"; [ $fails = 0 ]
