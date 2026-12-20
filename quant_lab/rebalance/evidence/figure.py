"""Generate the figure and the exact series from the unmodified study artifact."""
import csv
import json
import sys
from pathlib import Path

def draw(src,folder):
    rows = [r for r in csv.DictReader((src/"eur_recent"/"weekly.csv").open()) if r["capital"]=="250"]
    holdings = {}
    for name in ("trim","wait"):
        file = src/"eur_recent"/f"250_standard_{name}.jsonl"
        holdings[name] = list(map(json.loads,file.read_text().splitlines()))[:-1]
    result = []
    nav = {"trim":250., "wait":250.}
    for i,r in enumerate(rows):
        out = {"monday":r["date"], "cash_target":int(float(r["budget"])==0)}
        for name in nav:
            nav[name] *= 1+float(r[name])
            a = holdings[name][i]
            assert a["day"][:10]==r["date"]
            out[name+"_end"] = nav[name]
            out[name+"_left"] = a["gross"]*a["nav_before"] if out["cash_target"] else None
        result.append(out)
    with (folder/"eur250.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=list(out),lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    ink='#173247';grey='#475C70';line='#C7D5DB';blue='#244AB8';green='#057568'
    els=['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="700" viewBox="0 0 1040 700" role="img" aria-labelledby="tit desc">',
         '<title id="tit">Il saldo da 250 EUR e il valore delle monete rimaste in portafoglio</title>',
         '<desc id="desc">Nelle 41 settimane in cui era richiesta liquidità completa la V3.4 è uscita del tutto. Il paniere completo ha conservato ogni volta posizioni fino a 16,12 EUR.</desc>',
         '<rect width="1040" height="700" fill="white"/><g font-family="DejaVu Sans, Arial, sans-serif">']
    def rect(x,y,w,h,fill):
        els.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}"/>')
    def text(x,y,t,size=17,weight=400,color=ink,anchor='start'):
        els.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{t}</text>')
    def X(i):return 90+i*13
    def Y(v):return 369-8.3*(v-236)
    text(32,45,'Che cosa resta investito quando il bot vuole uscire?',30,700)
    text(32,78,'Simulazione con 250 EUR dal 7 luglio 2025 al 28 settembre 2026  ·  64 settimane',18,400,grey)
    for x,name,col in [(34,'V3.4 con paniere ridotto',green),(380,'Attesa con paniere completo',blue)]:
        rect(x,103,23,12,col)
        text(x+33,116,name,17,700,col)
    text(34,159,'Valore del conto a fine settimana, in euro',19,700)
    for v in (240,245,250,255,260):
        rect(90,Y(v),832,1.3 if v==250 else .7,grey if v==250 else line)
        text(76,Y(v)+6,str(v),15,400,grey,'end')
    for name,col in [('wait',blue),('trim',green)]:
        pts=[(90,Y(250))]+[(X(i+1),Y(r[name+'_end'])) for i,r in enumerate(result)]
        coords=' '.join(f'{x:.2f},{y:.2f}' for x,y in pts)
        els.append(f'<polyline points="{coords}" fill="none" stroke="{col}" stroke-width="3.3" stroke-linejoin="round" />')
        text(934,Y(nav[name])+6,f'{nav[name]:.2f}'.replace('.',','),17,700,col)
    text(34,411,'Monete rimaste dopo gli ordini nelle 41 settimane con obiettivo di liquidità',19,700)
    text(34,440,'La V3.4 è uscita del tutto ogni volta. Con il paniere completo sono rimasti fino a 16,12 EUR.',17,400,grey)
    for v in (0,5,10,15):
        rect(90,595-v*7.5,832,.8,line);text(76,601-v*7.5,str(v),15,400,grey,'end')
    for i,r in enumerate(result):
        if r['cash_target']:
            assert r["trim_left"]==0 and r["wait_left"]>0
            h = r["wait_left"]*7.5
            rect(X(i)+2,595-h,9,h,blue)
    for i,date in [(0,'Lug 2025'),(13,'Ott'),(26,'Gen 2026'),(39,'Apr'),(52,'Lug'),(64,'Set')]:
        text(X(i),621,date,15,400,grey,'middle')
    text(34,664,'Minimo simulato di 5 EUR per ordine e costo dello 0,45% per lato. I saldi includono le posizioni residue.',16,400,grey)
    (folder/"eur250.svg").write_text('\n'.join(els+['</g></svg>','']))

if __name__=="__main__":
    draw(Path(sys.argv[1]),Path(sys.argv[2]))
