# Verifica storica su 24 mesi

Dalla radice del progetto, con le dipendenze installate:

```sh
python -m unittest discover -s validation -v
python -m validation.robustness
```

Il secondo comando scarica gli archivi pubblici Binance Spot di BTCUSDT,
ETHUSDT e SOLUSDT per gli ultimi 24 mesi solari UTC conclusi. La validazione
richiede una serie oraria completa per ciascun mercato. Il report
`robustness_24m.json` contiene le date, le impronte delle serie, i registri
dello scenario base, i conteggi e gli esiti per scenario.

Il replay esistente genera i segnali una sola volta per mercato. I primi
60 intervalli inizializzano gli indicatori. La suddivisione cronologica è
12 mesi iniziali, 4 di verifica, 8 di valutazione finale. Si escludono
le operazioni a cavallo dei confini, senza ricostruire segnali sovrapposti.
I periodi possono sovrapporsi a studi precedenti, quindi questa prova
retrospettiva non sostituisce un test su dati futuri.

I conti virtuali sono indipendenti per mercato e periodo, con le
[ipotesi del simulatore](../paper/README.md). Il rendimento è sul saldo.
Le medie LONG e SHORT sono sul nozionale per operazione e includono i
costi base. Non sommare i rendimenti dei tre conti come un portafoglio.

Per ciascun mercato si ricampionano con reinserimento blocchi circolari di
5 operazioni chiuse consecutive del periodo finale, con costi base. Si
mantiene la lunghezza originale e si ricalcola il capitale composto per
5.000 percorsi con seme 42. Sotto 10 operazioni si omette la simulazione.
Il drawdown usa soltanto saldi realizzati. Le frequenze descrivono il
campione ricampionato e non stimano direttamente il rischio futuro.
