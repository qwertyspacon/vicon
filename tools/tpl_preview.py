"""Быстрая проверка нового site_tpl.html без полной сборки: берёт живую страницу, вынимает из неё данные и подставляет в новый шаблон.
Запуск: python3 tools/tpl_preview.py tovary [igrushki apteki]  (кладёт <сайт>/index.html в текущую папку; фото/шрифты — поменять IMG на живой адрес)"""
import re,subprocess,urllib.request,sys,os,time
old=subprocess.run(['git','-C',os.path.expanduser('~/workspace/projects/vicon-pages'),'show','HEAD:site_tpl.html'],capture_output=True,text=True).stdout
new=open(os.path.expanduser('~/workspace/projects/vicon-pages/site_tpl.html')).read()
ph=sorted(set(re.findall(r'__[A-Z]+__',old)))
for site in sys.argv[1:]:
    live=urllib.request.urlopen(f'https://qwertyspacon.github.io/vicon/{site}/?t={int(time.time())}').read().decode()
    pat='';seen=set();pos=0
    for m in re.finditer(r'__[A-Z]+__',old):
        pat+=re.escape(old[pos:m.start()]);k=m.group(0)[2:-2]
        pat+=f'(?P={k})' if k in seen else f'(?P<{k}>.*?)';seen.add(k);pos=m.end()
    pat+=re.escape(old[pos:])
    mm=re.fullmatch(pat,live,re.S)
    if not mm: sys.exit('не совпало '+site)
    out=new
    for k in seen: out=out.replace(f'__{k}__',mm.group(k))
    os.makedirs(site,exist_ok=True);open(f'{site}/index.html','w').write(out);print(site,'ok',len(out))
