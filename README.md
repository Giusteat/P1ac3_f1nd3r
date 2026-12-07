# Place Finder

Un agente che cerca locali commerciali in affitto a Berlino, li valuta per il tuo progetto e te li mostra in un'app con mappa. Il primo progetto è uno **studio di pole dance** a Mitte, Prenzlauer Berg e Friedrichshain. Il café arriverà dopo, con un secondo profilo.

È tutto gratis: gira su GitHub Actions, l'app è su GitHub Pages, l'AI è il piano gratuito di Groq (senza carta di credito) e le notifiche passano da Telegram.

## Cosa fa

Ogni 6 ore l'agente:

1. **Cerca** su Kleinanzeigen (categoria Gewerbeimmobilien, solo affitti) con le parole chiave del profilo, e sul resto del web con una ricerca DuckDuckGo che pesca le pagine di Immowelt, ImmoScout24, wohnglueck, Engel & Völkers e altri.
2. **Filtra** per CAP: tiene solo le zone che ti interessano.
3. **Legge** ogni annuncio nuovo: estrae affitto freddo, spese, caldo, IVA, piano, soffitto e disponibilità, scrive un riassunto con pro e contro, le domande da fare al proprietario e un messaggio in tedesco per chiedere la visita.
4. **Ricontrolla** gli annunci salvati: se un annuncio è stato tolto dal sito lo sposta nell'Archivio.
5. **Scarta i doppioni**: lo stesso locale pubblicato su più portali compare una volta sola.
6. **Ti avvisa** su Telegram quando trova qualcosa con punteggio 60 o più.
7. **Aggiorna l'app**.

Se l'AI gratuita non risponde (quota finita, servizio giù o chiave mancante), l'agente usa un punteggio a regole e rivaluta quegli annunci con l'AI al giro successivo.

## L'app

- **Tutti, Nuovi, Preferiti, Archivio.** "Nuovo" vuol dire non ancora aperto da te. Il cuore salva un annuncio nei Preferiti.
- **Archivio**: gli annunci chiusi o tolti dal sito non si cancellano mai. Restano con il loro prezzo, come storico di quanto costano i locali.
- **Lista e mappa**, con filtri per zona, affitto massimo e metratura. I più recenti stanno in cima.
- **Dettaglio**: affitto freddo e caldo separati (con "+ IVA" quando l'annuncio la nomina), superficie, €/m², soffitto, piano, disponibilità, provvigione. "/" vuol dire che l'annuncio non lo dice. Le frecce ‹ › (o i tasti ← →) passano all'annuncio successivo.
- **Limite affitto**: gli affitti oltre `max_rent_eur` del profilo (oggi 4.000 €) non si mostrano, ma restano nei dati. Conta il caldo se è indicato, altrimenti il freddo.
- Preferiti e note restano **nel browser** dove li metti: non si sincronizzano tra dispositivi.
- Si installa sul telefono come un'app: da Safari scegli "Aggiungi a Home", da Chrome "Installa app".

Per provare modifiche all'app senza toccare quella vera: lavora sul branch `anteprima`, che viene pubblicato su `/anteprima/`.

## Mettere online (circa 10 minuti, una volta sola)

1. **Crea il repository** su GitHub, già fatto: `P1ac3_f1nd3r`. Caricaci questi file. Deve essere **pubblico**: con l'account gratuito GitHub Pages funziona solo con i repository pubblici. Gli annunci sono già pubblici sui portali, e le tue note restano nel browser.
2. **Attiva Pages**: *Settings → Pages → Build and deployment → Source: GitHub Actions*.
3. **Attiva le Actions**: nella scheda *Actions*, se te lo chiede, conferma.
4. **Primo giro**: *Actions → Place Finder → Run workflow*. Dopo 3–5 minuti l'app è su `https://giusteat.github.io/P1ac3_f1nd3r/`.

### L'AI gratuita (Groq)

1. Registrati su [console.groq.com](https://console.groq.com): il piano Free non chiede la carta di credito.
2. In *API Keys* premi *Create API Key* e copia la chiave (inizia con `gsk_`).
3. Nel repository: *Settings → Secrets and variables → Actions → New repository secret*, nome `GROQ_API_KEY`, valore la chiave.

Senza chiave l'agente funziona lo stesso, ma usa solo il punteggio a regole.

### ImmoScout24 tramite Apify (facoltativo, gratis fino a 5 $ al mese)

ImmoScout24 blocca i server di GitHub, quindi passa da Apify (lettore `clearpath/immoscout24-api-pro`, circa 1,19 $ ogni 1.000 annunci).

1. Su [console.apify.com](https://console.apify.com) apri *Settings → API & Integrations* e copia il *Personal API token*.
2. Nel repository aggiungi il secret `APIFY_TOKEN` con quel valore.

L'agente lo usa **una volta al giorno**, chiede solo gli annunci nuovi rispetto al giro precedente e ha un tetto di 0,15 $ a giro: al massimo circa 4,50 $ al mese, dentro il piano gratuito. Le ricerche sono in `immoscout_urls` nel profilo: puoi sostituirle con l'indirizzo di una tua ricerca filtrata su immobilienscout24.de.

### Notifiche Telegram (facoltative)

1. Su Telegram scrivi a **@BotFather**, manda `/newbot` e segui le istruzioni. Ti dà un *token*.
2. Scrivi un messaggio qualsiasi al tuo bot, poi apri `https://api.telegram.org/bot<TOKEN>/getUpdates` e copia il numero in `"chat":{"id": ...}`.
3. Nel repository: *Settings → Secrets and variables → Actions → New repository secret*. Aggiungi `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID`.

## Cambiare cosa cerca

Tutto è in [`profiles/pole.yaml`](profiles/pole.yaml): CAP, metratura, affitto massimo, parole chiave e i requisiti in linguaggio normale che l'AI usa per dare il punteggio. Modifica il file su GitHub e salva: l'agente usa la versione nuova al giro successivo.

**Per il café**: copia `profiles/pole.yaml` in `profiles/cafe.yaml`, cambia `id`, `name`, metratura, parole chiave (Café, Gastronomie, Gastrofläche…) e requisiti (licenza gastro, cappa, scarico grassi…). Nell'app compare un selettore per passare da un progetto all'altro.

## Impostazioni facoltative

In *Settings → Secrets and variables → Actions → Variables*:

| Variabile | A cosa serve | Predefinito |
| --- | --- | --- |
| `KIEZ_MODEL` | Modello Groq | `openai/gpt-oss-120b` |
| `KIEZ_MAX_NEW` | Massimo di annunci nuovi valutati per giro | `15` |

Il piano gratuito di Groq limita soprattutto i token al minuto: l'agente fa una pausa di 20 secondi tra un annuncio e l'altro e, se arriva al limite, aspetta e riprova. Con 4 giri al giorno da 15 annunci resti dentro le quote. Se finiscono, l'agente usa le regole e recupera al giro dopo.

## Lanciarlo sul tuo computer

```bash
pip install -r requirements.txt
python -m pytest -q                       # test
export GROQ_API_KEY=gsk_...               # facoltativo
python -m agent.main --profile pole       # un giro dell'agente

cd web && npm install && npm run dev      # l'app su http://localhost:5173
```

## Struttura

```
agent/            l'agente (Python)
  sources/        Kleinanzeigen e ricerca web
  analyze.py      valutazione con AI (Groq) o a regole
  geocode.py      coordinate da OpenStreetMap
  main.py         un giro completo
profiles/         cosa cercare, un file per progetto
data/             gli annunci trovati (li scrive l'agente)
web/              l'app (React + Leaflet)
.github/workflows/radar.yml   automazione e pubblicazione
```

## Limiti onesti

- **I portali possono bloccare.** Kleinanzeigen per ora risponde ai server di GitHub. La ricerca DuckDuckGo invece li blocca spesso, quindi la parte "resto del web" trova poco. ImmoScout24 blocca quasi sempre la lettura diretta.
- **Diagnostica**: in `data/listings.json`, alla voce `meta.last_run`, trovi cosa ha risposto ogni sito e gli eventuali errori dell'ultimo giro.
- **L'agente legge solo annunci pubblici**, con pause tra le richieste, per uso privato. Se un portale te lo chiede, rispetta le sue condizioni d'uso.
- **La posizione sulla mappa** è precisa solo quando l'annuncio ha l'indirizzo. Altrimenti il segnaposto (tratteggiato) è al centro del CAP.
- **Il punteggio è un aiuto, non una verità.** Altezza del soffitto, vicini e cambio d'uso vanno sempre verificati alla visita.
