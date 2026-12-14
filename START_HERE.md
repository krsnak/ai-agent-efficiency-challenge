# AI Agent Efficiency Challenge v1.1

Jak efektivně dokáže váš AI agent vyřešit pět stejných technických úloh? Porovnáme úspěšnost prvních odevzdání, čistý čas řešení, celkový čas, lidské zásahy, tokeny a dodatečné náklady. Nejde o oficiální pořadí Terminal-Bench.

## Co potřebujete
Python 3.10+ a funkční Docker pro Linux/amd64 (Windows: Docker Desktop s Linux kontejnery; Mac: Docker Desktop nebo Colima; Linux: Docker Engine). Internet pro stažení veřejných obrazů a testovacích závislostí. Hodnocení nepotřebuje vlastní server ani placený modelový API klíč. Vlastní agent může mít své náklady. Na Windows použijte podle instalace `py -3`, na Macu `python3` místo `python`.

## Spuštění pomocí agenta
Zkopírujte [univerzální startovací prompt](AGENT_PROMPT.md) do svého AI agenta s přístupem k terminálu. Prompt pokrývá celý benchmark včetně hodnocení, exportu a úklidu. Věcné lidské zásahy a zásahy do řízení běhu evidujte odděleně; uveďte režim orchestrace. Ruční postup níže zůstává dostupný.

## Spuštění
V adresáři s `challenge.py` a `manifest.json` spusťte:

```sh
python challenge.py prepare
python challenge.py start pokus1 headless-terminal
```

Předejte agentovi celý výstup druhého příkazu. Agent pracuje pouze uvnitř určeného kontejneru pomocí uvedených příkazů Docker. Neprovádějte změny na hostiteli ani v jiných projektech. Po dokončení ukončete jeho práci a spusťte:

```sh
python challenge.py submit pokus1 headless-terminal
```

Stejně postupujte pro `sqlite-db-truncate`, `openssl-selfsigned-cert`, `extract-elf` a `write-compressor`. Celý benchmark zadejte agentovi jedním počátečním promptem. Pro jednotlivé úlohy použijte nový kontext řešitele, pokud je podporován; odchylku zveřejněte. Libovolný model, agentní systém a hardware jsou povoleny, včetně placených API s transparentně uvedenými dodatečnými náklady. Hodnotí se první odevzdání každé úlohy; neopakujte běhy za účelem výběru nejlepšího výsledku. Na každou úlohu máte 900 sekund od start do submit, řeší se postupně, pouze jeden hodnocený pokus. Vlastní testy a opravy před odevzdáním jsou dovoleny, čtení originálních testů či referenčních řešení, úpravy hodnoticího nástroje a rady člověka bez zaznamenání nikoliv. Žádné host mounty, předávané přihlašovací údaje nebo připojení Docker socketu do kontejneru. Pozdní odevzdání je 0, infrastrukturní chyba se eviduje zvlášť. Výsledek určuje odměna původního verifikátoru: nula je neúspěch i při úplném a konzistentním reportu samých úspěšných testů. Chyba vnějšího verifikátoru, timeout nebo chybějící či nekonzistentní důkazy zůstávají nevyhodnocené. Jde o transparentní komunitní self-report, nikoliv zabezpečený soutěžní systém. Obrazy jsou připnuté podle digestů; překlad amd64 na ARM může ovlivnit čas. Limit úlohy: 1 CPU a 2048 MiB RAM; limit úložiště není samostatně vynucen.

## Výsledky

```sh
python challenge.py report pokus1 --agent "agent" --model "model a verze" --tokens "nemereno" --cost "nemereno" --subscription "predplatne nebo neuvedeno" --interventions "vecne: nemereno; rizeni: nemereno"
python challenge.py cleanup pokus1
```

Výsledný text se zobrazí v terminálu a uloží do `runs/pokus1/comment.txt`; zkopírujte ho do komentáře. Strojově čitelný výsledek je v `runs/pokus1/report.json`. Skóre, čas, OS, CPU a RAM se zjišťují automaticky (v rámci dostupnosti OS; pokud běžíte ve WSL/VM, uveďte skutečný hardware pomocí `--hardware`). Agenta a model uveďte sami. Tokeny, náklady, předplatné a zásahy zadejte podle vlastní evidence; nedostupná data označte neměřeno. Tokeny uveďte včetně zdroje a rozsahu, například vstup + výstup, případně včetně cache. Čas zahrnuje modelové čekání a nástroje mezi start a submit, ne stažení obrazů nebo vyhodnocení. Celkový čas od zahájení přes přípravu, hodnocení, report až po úklid uveďte samostatně (pokud nebyl měřen, označte neměřeno). Technické spuštění a odevzdání se nepočítá jako věcný lidský zásah; každá rada, oprava či pomoc s řešením ano. Tokeny neměřené nejsou nula. Náklady 0 navíc nejsou totéž co bezplatný provoz celého systému. Výsledky s nevyhodnocenou úlohou nezahrnujte do celkového skóre 5/5.

Zdroj úloh: Terminal-Bench 2.0, https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6 . Balíček neobsahuje řešení ani testovací data, stahuje původní verifikátory až po odevzdání. Manifest obsahuje přesné zdrojové a obrazové identifikátory.

Ověřeno na macOS/Apple M1 s Colima/Rosetta: všech pět původních verifikátorů proběhlo úspěšně. Windows a Linux dosud prakticky neověřeny. Před spuštěním používejte izolovaný Docker bez důvěrných dat; nikdy nespouštějte cizí agentní příkazy přímo na hostiteli.
