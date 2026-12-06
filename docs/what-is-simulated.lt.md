# Kas šiame prototipe tikra, o kas ne

## Imituota (netikra)

- **Organizacijos išgalvotos.** „Example Community Clinic“ („Microsoft 365 Business Basic“) ir „Example Community Choir“ („Google Workspace Business Starter“) neegzistuoja. Jų naudotojai, programėlės, failai, nuorodos ir ID išgalvoti.
- **Jokio prisijungimo, jokio tinklo.** appwatch niekada nesusisiekia su „Microsoft“ ar „Google“. „Aplinka“ – tai JSON failų aplankas šiame kompiuteryje, atitinkantis tiekėjų dokumentuotų API atsakymų formą, bet parašytas rankomis.
- **Kiekvienas taisymas imituojamas.** Spustelėjus taisymą keičiami tie JSON failai. Pakeitimų žurnale rodoma užklausa, kurią siųstų tikra versija, kad IT pagalbininkas galėtų ją patikrinti, bet niekas nesiunčiama.
- **Ekranas „Microsoft/Google dabar paprašys jūsų prisijungti ir pritarti“ yra imituotas.** Tai paveikslas, kaip tikra versija elgtųsi prieš kiekvieną pakeitimą, su leidimu paprastais žodžiais. Puslapyje jis pažymėtas žodžiu IMITACIJA. Tikra versija atvertų paties „Microsoft“ ar „Google“ prisijungimo puslapį; šioje demonstracijoje niekas neprisijungia ir leidimo neprašo. Komandinėje eilutėje tokio ekrano nėra, ir žurnale tai užrašoma.
- **„Ar įjungtas audito registravimas?“ nuskaitomas iš pavyzdinio failo.** Tikras nustatymas yra „Exchange Online PowerShell“; tikro nuskaitymo dar neišbandėme.
- **Kasdienis patikrinimas imituojamas.** „Paleisti kitą kasdienį patikrinimą“ paleidžia kitą įrašytą dieną. Dienomis, kai „kompiuteris buvo išjungtas“, išgalvota aplinka vis tiek keičiasi, o kitas patikrinimas pasiveja.
- **„Tik demonstracijai: apsimesti, kad atlikau šiuos žingsnius“** atstoja žmogų, atliekantį vadovo žingsnius administravimo konsolėje.
- **Balo taškai yra pavyzdiniai svoriai**, parinkti idėjai parodyti. Jie nėra pagrįsti tyrimais.

## Tikra

- Patikrinimai, balas (ir taisyklė, kad kol atvira didelės rizikos problema, žyma nesako „Atrodo gerai“), trys taisymo lygiai, patvirtinimo langai, atšaukimas, apsauga nuo pasikeitusios būsenos ir pakeitimų žurnalas yra veikiantis kodas su automatiniais testais.
- Žurnale rodomos užklausos atitinka viešą „Microsoft“ ir „Google“ API dokumentaciją (nuorodos kode ir kataloge).
- Paprasta kalba parašyti paaiškinimai, poveikio darbuotojams langai ir vadovai yra anglų ir lietuvių kalbomis, paskelbti kaip atviras katalogas (CC BY 4.0).
- DI lentelėje naudojami tikri pranešimai: „Microsoft Message Center“ įrašai MC980252 ir MC1152323 bei „Google Workspace“ įrašai apie „Gemini“ (nuorodos prie kiekvieno įrašo).

## Kas dar neveikia

- Prisijungimas prie „Microsoft“ ar „Google“, saugomas skaitymo raktas ir rašymo leidimo prašymas spustelėjimo metu.
- Tikras planuoklis (įrankis dar pats nepasileidžia kartą per dieną).
- Visų darbuotojų pašto taisyklių ir bendrinamų failų skaitymas su deleguotais leidimais gali neveikti; tam reikia tikros bandomosios aplinkos.
- Pašto dėžutės lygmens persiuntimą („Exchange“) galima sutvarkyti tik pagal vadovą.
- Sąlyginės prieigos politikos tik pastebimos. Paties audito žurnalo („kas atliko pakeitimą“) neskaitome, tikriname tik ar audito registravimas įjungtas. Jei kompiuteris buvo išjungtas ilgiau nei 7 dienas, palyginimas su jūsų išsaugotu atskaitos tašku vis tiek pastebi kiekvieną pakeitimą; prarasti galima tik žinią, kas tai padarė.
- Prie kiekvieno taisymo nurodyti administratoriaus vaidmenys paimti iš „Microsoft“ API puslapių (2026-12-07) ir tikroje paskyroje neišbandyti. „Google“ taisymams bei kitų žmonių pašto taisyklėms ir failams jie netirti.
- „Google“ aplinkoje netikrinami kiti administratorių vaidmenys, „Gmail“ filtrai ir trečiųjų šalių programėlių jungimo nustatymas.
- Lietuvišką tekstą dar turi peržiūrėti gimtakalbis. Puslapiai neišbandyti su ekrano skaitytuvu.
- Niekas už projekto ribų juo dar nesinaudojo.

## Kaip veiktų saugomas skaitymo raktas

Kasdienis patikrinimas vyksta niekam nestebint, todėl jam reikia prisijungimo rakto. appwatch saugotų **deleguotą** raktą (atnaujinimo raktą, refresh token), leidžiantį tik **skaityti**, pačios organizacijos kompiuteryje, to kompiuterio apsaugotoje saugykloje. Ši skaitymo prieiga yra nuolatinė: ji galioja, kol raktas nebegalioja arba yra pašalinamas. Ji niekada nepatenka į mūsų valdomą serverį. Rašymo prieiga niekada nesaugoma. Kiekvienas taisymas paprašo administratoriaus prisijungti ir patvirtinti būtent tą pakeitimą spustelėjimo akimirką.
