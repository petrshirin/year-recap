#!/usr/bin/env python3
"""Сценарии викторины в настоящем браузере: счёт и блокировка листания.

  python3 evals/quiz_test.py RECAP.html [--only twice,locked]

RECAP.html — собранный рекап с викториной (например, рекап Сэма из evals/check.py --keep).
В копию страницы добавляется скрипт, который жмёт клавиши, тапает, свайпает и стирает слой: шлёт из страницы
события pointer, click и keydown в той последовательности, что даёт мышь (это не настоящий ввод), и сверяет, что видно на экране.
Каждый сценарий — в своём фрейме, все фреймы — на одной странице и в одном запуске headless Chrome с --dump-dom.
Печатает ok или FAIL на сценарий, код выхода 1, если что-то не прошло. evals/check.py зовёт run().
Только стандартная библиотека; браузер ищется и запускается так же, как в scripts/build.py.
"""
import argparse, html, json, os, re, subprocess, sys, tempfile

sys.dont_write_bytecode = True
EVALS = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(EVALS), "scripts")

# Что проверяет каждый сценарий
SCENARIOS = {
    "twice": "ответ, уход с карточки и возврат, тот же ответ ещё раз (так получалось «7 / 6»)",
    "allright": "все ответы верные — счёт N / N",
    "spam": "каждый вопрос отвечен стиранием и нажатием, дважды, другим вариантом, после возврата на карточку — счёт не больше N",
    "free": "до первого ответа →, пробел, тап справа, свайп и › уводят с викторины, свайп по варианту — не ответ",
    "locked": "после первого ответа →, пробел, тап справа, свайп, › и адрес #N не уводят с карточки до экрана счёта",
    "final": "на экране счёта →, «Дальше», тап справа и свайп уводят дальше",
    "replay": "«Сыграть ещё раз» обнуляет счёт и снова разрешает листать до первого ответа",
    "back": "назад (←, тап слева, свайп вправо, ‹) работает и посреди начатой викторины",
}

# Скрипт внутри страницы рекапа. Состояние читается с экрана: номер вопроса, счёт, видимость кнопки «Следующий»
JS = r"""
(()=>{
const T=new URLSearchParams(location.search).get('t'),res=[],errs=[];addEventListener('error',e=>errs.push(String(e.message)));
const sleep=ms=>new Promise(r=>setTimeout(r,ms)),q=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
const cards=()=>all('section.card'),cur=()=>cards().findIndex(e=>e.classList.contains('on'));
const opts=()=>all('#quiz .opt'),mark=o=>o.querySelector('.fo').textContent.includes('✓');
const good=()=>opts().find(mark).querySelector('span'),bad=()=>opts().find(o=>!mark(o)).querySelector('span');
const num=()=>{const m=/^(\d+) \/ (\d+)/.exec((q('#quiz .s.ctr')||{}).textContent||'');return m?+m[1]:0};            // номер вопроса, 0 — не вопрос
const total=()=>{const m=/(\d+)\s*\/\s*(\d+)/.exec(q('#q0')?q('#quiz .d').textContent:'');return m?[+m[1],+m[2]]:null}; // экран счёта: [счёт, вопросов]
const answered=()=>!!q('#qn')&&q('#qn').style.visibility==='visible',shook=()=>q('#quiz').classList.contains('nope');
const calm=()=>q('#quiz').classList.remove('nope');
const chk=(what,ok,got)=>res.push([what,!!ok,got===undefined?'':String(got)]);
const fire=(el,type,x,y)=>el.dispatchEvent(new (type==='click'?MouseEvent:PointerEvent)(type,{bubbles:true,cancelable:true,composed:true,view:window,
  clientX:x,clientY:y,pointerId:1,pointerType:'mouse',isPrimary:true,button:0,buttons:/down|move/.test(type)?1:0,detail:type==='click'?1:0}));
// Нажатие со сдвигом: pointerdown, pointermove, pointerup там, где отпустили, и click общему предку — как у мыши (палец после сдвига click не даёт)
const press=async(x,y,dx=0)=>{const a=document.elementFromPoint(x,y);fire(a,'pointerdown',x,y);for(let k=1;k<=4;k++)fire(a,'pointermove',x+dx*k/4,y);
  const b=document.elementFromPoint(x+dx,y)||a;fire(b,'pointerup',x+dx,y);let c=a;while(c&&!c.contains(b))c=c.parentElement;if(c)fire(c,'click',x+dx,y);await sleep(30)};
const tap=el=>{const r=el.getBoundingClientRect();return press(r.left+r.width/2,r.top+r.height/2)};
const edge=side=>{const r=q('#st').getBoundingClientRect();return press(r.left+r.width*(side>0?.85:.1),r.top+r.height*.04)};      // полоса сверху
const swipe=(el,dir)=>{const r=el.getBoundingClientRect();return press(dir<0?r.right-6:r.left+6,r.top+r.height/2,dir*60)};           // dir -1 — влево, вперёд
const key=async k=>{document.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}));await sleep(30)};
const scratch=async el=>{const cv=el.closest('.opt').querySelector('canvas'),r=cv.getBoundingClientRect();let x=r.left+3,y=r.top+r.height/2;fire(cv,'pointerdown',x,y);
  for(let k=1;k<=24;k++){x=k%2?r.right-3:r.left+3;y=r.top+r.height*(.15+.7*k/24);fire(cv,'pointermove',x,y)}fire(cv,'pointerup',x,y);fire(cv,'click',x,y);await sleep(30)};
const finish=async()=>{for(let n=0;n<30&&!q('#q0');n++){if(!answered())await tap(good());await tap(q('#qn'))}};
let QZ=-1;
const enter=async()=>{QZ=cards().findIndex(e=>e.querySelector('#quiz'));location.hash='#'+QZ;await sleep(60);await key('ArrowRight');chk('на викторине, вопрос 1',cur()===QZ&&num()===1,cur()+' '+num())};
const S={
 twice:async()=>{await enter();await tap(good());await key('ArrowLeft');chk('← ушла назад',cur()===QZ-1,cur());await key('ArrowRight');
  chk('→ вернулась на викторину',cur()===QZ,cur());chk('вопрос 1 показан отвеченным',num()===1&&answered(),num()+' '+answered());
  await tap(good());await finish();const t=total();chk('счёт N / N, не больше',t&&t[0]===t[1],t&&t.join(' / '))},
 allright:async()=>{await enter();await finish();const t=total();chk('счёт N / N',t&&t[0]===t[1]&&t[1]>0,t&&t.join(' / '))},
 spam:async()=>{await enter();let want=0;for(let k=0;k<30&&!q('#q0');k++){
  if(k%2){await scratch(bad())}else{await scratch(good());want++}                           // первый ответ — стиранием
  await tap(good());await tap(good());await tap(bad());await scratch(good());await scratch(bad());   // нажатия, двойное, другой вариант
  await key('ArrowLeft');await key('ArrowRight');await tap(good());await scratch(good());     // ушёл, вернулся, снова
  await tap(q('#qn'))}
  const t=total();chk('счёт не больше числа вопросов',t&&t[0]<=t[1],t&&t.join(' / '));chk('засчитан только первый ответ: '+want,t&&t[0]===want,t&&t.join(' / '))},
 free:async()=>{await enter();for(const [what,act] of [['→',()=>key('ArrowRight')],['пробел',()=>key(' ')],['тап справа',()=>edge(1)],
   ['свайп влево',()=>swipe(q('#quiz h2'),-1)],['›',()=>tap(q('#nx'))],['свайп по варианту',()=>swipe(good(),-1)]]){
  await act();chk(what+' уводит дальше',cur()===QZ+1,cur());await key('ArrowLeft')}
  chk('свайп по варианту — не ответ',cur()===QZ&&num()===1&&!answered(),num()+' '+answered())},
 locked:async()=>{await enter();await tap(good());await key('ArrowRight');chk('→ после ответа — вопрос 2 на той же карточке',cur()===QZ&&num()===2,cur()+' '+num());
  for(const [what,act] of [['→',()=>key('ArrowRight')],['пробел',()=>key(' ')],['тап справа',()=>edge(1)],['свайп влево',()=>swipe(q('#quiz h2'),-1)],
    ['свайп по варианту',()=>swipe(good(),-1)],['›',()=>tap(q('#nx'))],['адрес #'+(QZ+2),async()=>{location.hash='#'+(QZ+2);await sleep(60)}]]){
   calm();await act();chk(what+': остались на вопросе 2 без ответа',cur()===QZ&&num()===2&&!answered(),cur()+' '+num()+' '+answered());chk(what+': карточка качнулась',shook())}
  chk('адрес снова указывает на викторину',location.hash==='#'+(QZ+1),location.hash);
  await tap(bad());await tap(q('#nx'));chk('› после ответа — вопрос 3',cur()===QZ&&num()===3,cur()+' '+num());
  await tap(good());await edge(1);chk('тап справа после ответа — вопрос 4',cur()===QZ&&num()===4,cur()+' '+num());
  await tap(good());await swipe(q('#quiz h2'),-1);chk('свайп после ответа — вопрос 5',cur()===QZ&&num()===5,cur()+' '+num());
  for(let n=0;n<30&&!q('#q0');n++){if(!answered())await tap(good());await key('ArrowRight');if(cur()!==QZ)break}
  chk('→ довела до экрана счёта, не уйдя с карточки',cur()===QZ&&!!q('#q0'),cur())},
 final:async()=>{await enter();await finish();chk('экран счёта',!!q('#q0'));
  for(const [what,act] of [['→',()=>key('ArrowRight')],['«Дальше»',()=>tap(q('#quiz [data-go]'))],['тап справа',()=>edge(1)],['свайп влево',()=>swipe(q('#quiz h2'),-1)]]){
   await act();chk(what+' на экране счёта уводит дальше',cur()===QZ+1,cur());await key('ArrowLeft');chk('назад — снова экран счёта',cur()===QZ&&!!q('#q0'),cur())}},
 replay:async()=>{await enter();await finish();let t=total();chk('сначала N / N',t&&t[0]===t[1],t&&t.join(' / '));
  await tap(q('#q0'));chk('«Сыграть ещё раз» — вопрос 1 без ответа',cur()===QZ&&num()===1&&!answered(),num()+' '+answered());
  await key('ArrowRight');chk('до первого ответа → уводит дальше',cur()===QZ+1,cur());await key('ArrowLeft');
  await tap(bad());await key('ArrowRight');chk('после ответа → — вопрос 2 на той же карточке',cur()===QZ&&num()===2,cur()+' '+num());
  calm();await key('ArrowRight');chk('без ответа на вопрос 2 → заблокирован',cur()===QZ&&num()===2&&shook(),cur()+' '+num()+' '+shook());
  await finish();t=total();chk('счёт с нуля: N−1 / N',t&&t[0]===t[1]-1,t&&t.join(' / '))},
 back:async()=>{await enter();await tap(good());await tap(q('#qn'));chk('вопрос 2, викторина начата',cur()===QZ&&num()===2,cur()+' '+num());
  for(const [what,act] of [['←',()=>key('ArrowLeft')],['тап слева',()=>edge(-1)],['свайп вправо',()=>swipe(q('#quiz h2'),1)],['‹',()=>tap(q('#pv'))]]){
   await act();chk(what+' уводит назад',cur()===QZ-1,cur());await key('ArrowRight');chk('→ обратно на вопрос 2',cur()===QZ&&num()===2,cur()+' '+num())}}};
(async()=>{for(let n=0;n<200&&cur()<0;n++)await sleep(25);await sleep(100);
 try{await S[T]()}catch(e){res.push(['сценарий упал: '+e,false,''])}
 errs.forEach(e=>res.push(['ошибка на странице: '+e,false,'']));parent.postMessage({t:T,res},'*')})();
})();
"""


def run(page, only=None):
    """Сценарии на собранном рекапе. Возвращает ({сценарий: [[проверка, прошла, что увидели], ...]}, ошибка или None)."""
    sys.path.insert(0, SCRIPTS)
    try:
        from build import browser, real_home                         # тот же браузер и та же HOME, что у сборщика
    finally:
        sys.path.pop(0)
    exe = browser()
    if not exe:
        return None, "нет Chrome, Edge или Chromium"
    names = [n for n in SCENARIOS if not only or n in only]
    with open(page, encoding="utf-8") as f:
        src = f.read()
    at = src.rfind("</body>")
    if at < 0 or not re.search(r'"type":\s*"quiz"', src):
        return None, "в странице нет викторины"
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "recap.html"), "w", encoding="utf-8") as f:
            f.write(src[:at] + "<script>" + JS + "</script>" + src[at:])
        # Фреймы — сеткой и все на экране, чтобы браузер не притормаживал невидимые. 600×500 шире 1:1 — видны кнопки ‹ ›
        with open(os.path.join(tmp, "all.html"), "w", encoding="utf-8") as f:
            f.write("<style>body{margin:0;display:grid;grid-template-columns:repeat(4,600px)}iframe{width:600px;height:500px;border:0}</style><pre id=res></pre>"
                    f"<script>const got={{}};addEventListener('message',e=>{{if(e.data&&e.data.t){{got[e.data.t]=e.data.res;"
                    f"document.getElementById('res').textContent=JSON.stringify(got)}}}})</script>"
                    + "".join(f'<iframe src="recap.html?t={n}"></iframe>' for n in names))
        url = "file:///" + os.path.join(tmp, "all.html").replace("\\", "/").lstrip("/")
        cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--use-mock-keychain", "--password-store=basic",
               f"--user-data-dir={os.path.join(tmp, 'profile')}", "--virtual-time-budget=30000", f"--window-size=2400,{(len(names) + 3) // 4 * 500}",
               "--dump-dom", url]
        try:
            dom = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=real_home()).stdout
        except subprocess.TimeoutExpired:
            return None, "браузер не уложился в 180 с"
    m = re.search(r"<pre id=\"?res\"?>(.*?)</pre>", dom, re.S)
    got = json.loads(html.unescape(m.group(1))) if m and m.group(1).strip() else {}
    lost = [n for n in names if n not in got]
    return {n: got[n] for n in names if n in got}, (f"сценарии не доиграли: {', '.join(lost)}" if lost else None)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("page"), a.add_argument("--only", help="сценарии через запятую: " + ",".join(SCENARIOS))
    a = a.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    res, err = run(a.page, a.only and a.only.split(","))
    bad = 0
    for name, rows in (res or {}).items():
        fails = [r for r in rows if not r[1]]
        bad += bool(fails)
        print(f"{'FAIL' if fails else 'ok':4}  {name}: {SCENARIOS[name]}")
        for what, ok, seen in rows:
            print(f"        {'+' if ok else '-'} {what}" + (f"  [{seen}]" if seen and not ok else ""))
    if err:
        print("! " + err)
    return 1 if bad or err else 0


if __name__ == "__main__":
    sys.exit(main())
