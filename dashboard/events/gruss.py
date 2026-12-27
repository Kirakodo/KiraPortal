"""Grußtext am Lichtvorhang: gruss.py WORT WORT ... (je Wort 4 Sekunden, höchstens 4 Wörter mit 6 Buchstaben). --trocken = ohne Bluetooth"""
import sys;sys.path+=["/config/govee"]
import asyncio
import silvester as s
s.S.update({k:v.split() for k,v in {"B":"11110 10001 10001 11110 10001 10001 11110","C":"01110 10001 10000 10000 10000 10001 01110","D":"11110 10001 10001 10001 10001 10001 11110","G":"01110 10001 10000 10111 10001 10001 01110","K":"10001 10010 10100 11000 10100 10010 10001","L":"10000 10000 10000 10000 10000 10000 11111","P":"11110 10001 10001 11110 10000 10000 10000","Q":"01110 10001 10001 10001 10101 10010 01101","T":"11111 00100 00100 00100 00100 00100 00100","V":"10001 10001 10001 10001 10001 01010 00100","W":"10001 10001 10001 10101 10101 10101 01010","X":"10001 10001 01010 00100 01010 10001 10001","Y":"10001 10001 01010 00100 00100 00100 00100","Z":"11111 00001 00010 00100 01000 10000 11111"}.items()})
F=[s.ROT,s.GELB,(0,255,0),s.TUERKIS]
worte=[w for w in ("".join(c for c in a.upper() if c in s.S and c!=" ")[:6] for a in sys.argv[1:] if a[:2]!="--") if w][:4]
s.plan=lambda zaehlen,rest:[(i*4,w,[(s.Bild().text(w,F[i]),0)]) for i,w in enumerate(worte)]
s.open=lambda p,*a,**k:open(p.replace("silvester.log","gruss.log"),*a,**k)
if __name__=="__main__" and worte:
    async def los():
        await s.main("+12",0,"--trocken" not in sys.argv);await asyncio.sleep(3.5)
    asyncio.run(los())
