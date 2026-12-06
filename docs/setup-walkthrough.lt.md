# Kaip paruošti appwatch savo organizacijai

**Būsena: suplanuotas diegimas, dar nesukurtas.** Šis prototipas veikia tik su išgalvotais duomenimis. Jis dar negali prisijungti prie „Microsoft“ ar „Google“, ir niekas dar nėra atlikęs šių žingsnių su appwatch tikroje paskyroje. Žingsniai paimti iš pačių „Microsoft“ ir „Google“ dokumentacijos (tikrinta 2026 m. gruodžio 7 d.). Ekranai ir mygtukų pavadinimai gali šiek tiek skirtis.

**Šis žingsnis yra sunkiausia appwatch dalis.** appwatch veikia jūsų kompiuteryje ir tik jūsų organizacijai, todėl nėra tarpininkės įmonės, kuri laikytų jūsų duomenis ar raktus. Kaina – jūs patys turite pasakyti „Microsoft“ arba „Google“, kad šiam įrankiui leidžiama peržiūrėti jūsų nustatymus. Iždininkui ar savanorių koordinatoriui tai didžiausia kliūtis. Šį žingsnį supaprastinti – vienas pagrindinių pirmųjų darbo metų tikslų.

## Prieš pradedant

- Apie 20–30 minučių.
- Kompiuteris, kurį organizacija naudoja reguliariai (patikrinimas vyksta kartą per dieną, kai jis įjungtas).
- Administratoriaus paskyra: „Microsoft 365“ – **visuotinis administratorius** (Global Administrator); „Google Workspace“ – **pagrindinis administratorius** (super admin).
- Jei turite IT pagalbininką, paprašykite jo pasėdėti kartu. Programuoti mokėti nereikia.

## Ką appwatch saugo jūsų kompiuteryje

- **Skaitymas:** kad galėtų tikrinti kartą per dieną neprašydamas kaskart prisijungti, appwatch saugo prisijungimo raktą, kuris leidžia tik **skaityti** nustatymus. Jis saugomas tik šiame kompiuteryje, niekada ne mūsų serveryje. Bet kas, galintis naudotis šio kompiuterio paskyra, galėtų juo perskaityti tuos pačius nustatymus, todėl naudokite kompiuterį su atskiru slaptažodžiu, o nustoję naudotis appwatch, pašalinkite jo prieigą (paskutinis skyrius).
- **Keitimas:** appwatch niekada nesaugo leidimo ką nors keisti. Kai spustelite taisymą, „Microsoft“ arba „Google“ paprašo prisijungti ir sutikti su būtent tokiu pakeitimu, tą pačią akimirką. (Demonstracijoje tai rodoma ekranu su žyma IMITACIJA; prisijungimo nėra.)
- **Pakeitimų žurnalas** (kas pakeista, su nustatymu prieš ir po) taip pat saugomas šiame kompiuteryje.

## „Microsoft 365“ („Business Basic“ arba „Standard“)

1. Atidarykite „Microsoft Entra“ administravimo centrą https://entra.microsoft.com ir prisijunkite administratoriaus paskyra.
2. Meniu eikite į **App registrations** (skiltyje Entra ID / Applications) ir spustelėkite **New registration**.
3. Pavadinimas: `appwatch (jūsų organizacijos pavadinimas)`.
4. „Supported account types“: pasirinkite **Accounts in this organizational directory only** (viena organizacija). Taip įrankis apribojamas tik jūsų organizacija.
5. „Redirect URI“: pasirinkite **Public client/native (mobile & desktop)** ir įrašykite `http://localhost`. Spustelėkite **Register**.
6. Atsidariusiame puslapyje nukopijuokite dvi reikšmes į appwatch diegimo langą: **Application (client) ID** ir **Directory (tenant) ID**. Tai ne slaptažodžiai.
7. Eikite į **API permissions** > **Add a permission** > **Microsoft Graph** > **Delegated permissions** ir pažymėkite appwatch nurodytus skaitymo leidimus (žr. „Kokie leidimai“ žemiau). Spustelėkite **Add permissions**.
8. Spustelėkite **Grant admin consent for (jūsų organizacija)** ir patvirtinkite. Būsenos stulpelyje turėtų atsirasti žalios varnelės.
9. **Nekurkite** kliento slaptažodžio (client secret). appwatch prisijungia per naršyklę, kaip bet kuri kompiuterio programa.
10. Grįžkite į appwatch ir spustelėkite **Prisijungti**. Naršyklėje atsidarys „Microsoft“ prisijungimo puslapis. Prisijungus appwatch atliks pirmą patikrinimą ir išsaugos šiandienos nustatymus kaip atskaitos tašką.

## „Google Workspace“ („Business Starter“)

1. Atidarykite https://console.cloud.google.com pagrindinio administratoriaus paskyra ir sukurkite projektą `appwatch`.
2. Skiltyje **APIs & Services** > **Library** įjunkite **Admin SDK API** (ir, jei appwatch paprašys, „Gmail“ bei „Drive“ API).
3. Skiltyje **OAuth consent screen** pasirinkite **Internal**. Vidinėmis (Internal) programomis gali naudotis tik jūsų organizacijos žmonės, ir joms nereikia „Google“ peržiūros.
4. Skiltyje **Credentials** > **Create credentials** > **OAuth client ID** pasirinkite **Desktop app**. Nukopijuokite **Client ID** į appwatch diegimo langą.
5. Grįžkite į appwatch, spustelėkite **Prisijungti su „Google“** ir sutikite su rodomais skaitymo leidimais.

## Kokie leidimai (IT pagalbininkams)

Skaitymas, saugomas šiame kompiuteryje kasdieniam patikrinimui („Microsoft Graph“, deleguoti): `Directory.Read.All`, `Application.Read.All`, `Policy.Read.All`, `ServiceMessage.Read.All`, o persiuntimo taisyklėms ir failų bendrinimui – `MailboxSettings.Read` ir `Files.Read.All`.

Prašoma tik spustelėjus taisymą: `Application.ReadWrite.All` (išjungti ar ištrinti programėlę), `MailboxSettings.ReadWrite` (išjungti pašto taisyklę), `Files.ReadWrite.All` (pašalinti viešą nuorodą), `Policy.ReadWrite.ConditionalAccess` (numatytieji saugos nustatymai), `Policy.ReadWrite.Authorization` (neleisti darbuotojams jungti programėlių), `RoleManagement.ReadWrite.Directory` (pašalinti administratoriaus vaidmenį).

**Atviros problemos, dar neišspręstos:**

- Su deleguotais leidimais administratorius paprastai gali skaityti tik tas pašto taisykles ir failus, kuriuos gali atidaryti jo paties paskyra. Norint perskaityti visų darbuotojų taisykles ir bendrinamus failus, gali prireikti programos leidimų arba papildomos prieigos prie pašto dėžučių. Tai reikia išbandyti tikroje bandomojoje aplinkoje.
- Pašto dėžutės lygmens persiuntimas matomas tik per „Exchange Online PowerShell“, ne per „Microsoft Graph“.
- „Google“ aplinkoje kito žmogaus „Gmail“ persiuntimui ar „Drive“ failams perskaityti paprastai reikia paslaugos paskyros su viso domeno įgaliojimu (domain-wide delegation), o tai paruošti sunkiau nei aukščiau aprašyti žingsniai.

## Kokio administratoriaus vaidmens reikia kiekvienam taisymui (IT pagalbininkams)

Žmogus, kuris prisijungia patvirtinti taisymą, turi turėti administratoriaus vaidmenį, kuriam leidžiama tą pakeitimą atlikti. Čia – vaidmenys, kuriuos nurodo pačios „Microsoft“ API puslapiai (tikrinta 2026 m. gruodžio 7 d.). **Niekas jų su appwatch tikroje paskyroje neišbandė.** Jie svarbūs, kai spaudo ne visuotinis administratorius (pavyzdžiui, IT pagalbininkas, dirbantis kelioms organizacijoms).

| Taisymas | „Microsoft 365“ vaidmuo, nurodytas „Microsoft“ puslapyje |
|---|---|
| Neleisti darbuotojams patiems jungti programėlių (autorizavimo politika) | **Privileged Role Administrator** – mažiausių teisių vaidmuo sąraše |
| Pašalinti kam nors administratoriaus vaidmenį | **Privileged Role Administrator** – mažiausių teisių vaidmuo sąraše |
| Sustabdyti ar ištrinti programėlę (service principal) | **Cloud Application Administrator** arba **Application Administrator** (trynimui – taip pat Security Administrator). Nepatikrinome, kokio vaidmens reikia ištrintai programėlei atkurti |
| Įjungti numatytuosius saugos nustatymus | Bent **Conditional Access Administrator** |
| Išjungti pašto taisyklę; pašalinti viešą nuorodą | „Microsoft“ puslapiuose jokio Entra vaidmens nenurodoma. Kito žmogaus taisyklėms ar failams keisti reikia prieigos prie jo pašto dėžutės ar failo; su vieno administratoriaus prisijungimu neišbandyta |
| „Google“ taisymai | Dar netirta. Kito žmogaus „Gmail“ nustatymams ar „Drive“ failams keisti paprastai reikia paslaugos paskyros su viso domeno įgaliojimu |

Tas pats tekstas rodomas skiltyje „IT pagalbininkams“ kiekviename demonstracijos patvirtinimo ekrane.

## Kaip pašalinti appwatch prieigą

- „Microsoft“: Entra administravimo centras > **App registrations** > appwatch > **Delete**. Tai pašalina prieigą visiems.
- „Google“: ištrinkite OAuth klientą (arba visą `appwatch` projektą) „Cloud“ konsolėje.
- Tada ištrinkite appwatch aplanką savo kompiuteryje – kartu bus ištrintas saugomas skaitymo raktas ir pakeitimų žurnalas.
