<p align="center">
  <img src="custom_components/kiertokapula/brand/icon@2x.png" alt="Kiertokapula" width="128">
</p>

<h1 align="center">Kiertokapula</h1>

<p align="center">
🗑️ Home Assistant -integraatio: näet Kiertokapulan asiakasnetistä, milloin jäteastiasi tyhjennetään.<br>
<em>Waste bin emptying days for customers of Kiertokapula in Finland.</em>
</p>

<p align="center">
  <a href="https://github.com/PilcQ/ha-kiertokapula/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/PilcQ/ha-kiertokapula/validate.yml?branch=main&label=Validate&logo=github" alt="Validate"></a>
  <a href="https://github.com/PilcQ/ha-kiertokapula/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/PilcQ/ha-kiertokapula/tests.yml?branch=main&label=Tests&logo=pytest" alt="Tests"></a>
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=PilcQ&repository=ha-kiertokapula&category=integration"><img src="https://img.shields.io/badge/Marketplace-Default-41BDF5.svg?logo=home-assistant" alt="Marketplace"></a>
  <a href="https://github.com/PilcQ/ha-kiertokapula/releases"><img src="https://img.shields.io/github/v/release/PilcQ/ha-kiertokapula?include_prereleases&label=release" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/PilcQ/ha-kiertokapula" alt="License"></a>
  <a href="https://www.home-assistant.io/"><img src="https://img.shields.io/badge/Home%20Assistant-2026.3%2B-41BDF5?logo=home-assistant" alt="Home Assistant"></a>
  <a href="https://analytics.home-assistant.io/custom_integrations.json"><img src="https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=installations&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.kiertokapula.total" alt="Installations"></a>
  <a href="https://github.com/PilcQ/ha-kiertokapula/commits/main"><img src="https://img.shields.io/github/last-commit/PilcQ/ha-kiertokapula" alt="Last commit"></a>
  <a href="https://github.com/PilcQ/ha-kiertokapula/issues"><img src="https://img.shields.io/github/issues/PilcQ/ha-kiertokapula" alt="Issues"></a>
  <a href="https://github.com/PilcQ/ha-kiertokapula/stargazers"><img src="https://img.shields.io/github/stars/PilcQ/ha-kiertokapula?style=flat" alt="Stars"></a>
  <a href="https://www.buymeacoffee.com/pilcq"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-pilcq-FFDD00?logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>
</p>

> [!NOTE]
> Tämä on epävirallinen harrasteprojekti. Kiertokapula Oy ei ole tehnyt, hyväksynyt eikä tue integraatiota.

> 🌐 **Esittely kuvien kanssa:** [mitä integraatio tekee ja miten saat sen käyttöön](https://www.kulppalabs.fi/home-assistant/kiertokapula/) (Kulppa Labs)

## Mitä integraatio tekee

<p align="center"><img src="docs/images/card-overview.png" alt="Kiertokapula-kortin yleiskuva esimerkkitiedoilla" width="400"></p>

- Näyttää seuraavan tyhjennyspäivän ja sen, mitkä astiat silloin tyhjennetään
- Tekee jokaiselle astialle omat sensorit: sekajäte, biojäte, kartonki, muovi, lasi, metalli ja niin edelleen
- Lisää kaikki tiedossa olevat tyhjennyspäivät Home Assistantin kalenteriin
- Kertoo tyhjennysvälin ja tyhjennyksen hinnan sekä väliin jääneet tyhjennykset ja keskeytykset, jos asiakasnetti ilmoittaa ne
- Sisältää kojelautakortin, jossa on neljä näkymää
- Huomaa, jos Kiertokapula siirtää tyhjennyspäivää esimerkiksi pyhien takia, ja näyttää siirron kortissa
- Sisältää automaatiopohjat, jotka muistuttavat tyhjennyksestä ja ilmoittavat siirtyneestä päivästä puhelimeen

Integraatio vain lukee tietoja. Se ei muuta sopimuksia eikä tilaa tyhjennyksiä.

## Ennen asennusta

Tarvitset käyttäjätunnuksen ja salasanan [Kiertokapulan asiakasnettiin](https://asiakasnetti.kiertokapula.fi). Luo ne **Luo tunnukset** -linkistä. Tarvitset siihen asiakasnumeron ja laskun numeron, jotka ovat viimeisimmässä laskussa. Suomi.fi-tunnistautuminen ei toimi integraatiossa. Asiakasnetti uudistui 18.5.2026, eivätkä sitä vanhemmat tunnukset enää toimi.

## Asennus

### Marketplace (suositeltu)

[![Avaa Home Assistantissa](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=PilcQ&repository=ha-kiertokapula&category=integration)

Kiertokapula löytyy Home Assistantin Marketplacesta. Se vaatii Home Assistant 2026.3:n tai uudemman.

1. Avaa **Asetukset → Marketplace** tai paina yllä olevaa painiketta.
2. Hae **Kiertokapula** ja asenna se.
3. Käynnistä Home Assistant uudelleen.

### Käsin

1. Lataa `kiertokapula.zip` [uusimmasta julkaisusta](https://github.com/PilcQ/ha-kiertokapula/releases/latest).
2. Pura se kansioon `config/custom_components/kiertokapula`.
3. Käynnistä Home Assistant uudelleen.

## Käyttöönotto

[![Lisää integraatio](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=kiertokapula)

**Asetukset → Laitteet ja palvelut → Lisää integraatio → Kiertokapula**

| Kenttä | Pakollinen | Selitys |
|---|---|---|
| Käyttäjätunnus | Kyllä | Asiakasnetin käyttäjätunnus, jonka loit itse. Se ei ole asiakasnumero. |
| Salasana | Kyllä | Asiakasnetin salasana |

Tunnukset tallennetaan vain omaan Home Assistantiisi, ja ne lähetetään vain Kiertokapulan asiakasnettiin. Voit vaihtaa ne valikosta (⋮) → **Määritä uudelleen**. Jos salasana lakkaa toimimasta, Home Assistant pyytää uutta.

## Entiteetit

Tunnukset ovat esimerkkejä. Ne riippuvat Home Assistantin kielestä, omista astioistasi ja alueesta, jonka valitset laitteelle: jos alue on Piha, tunnus alkaa `sensor.piha_kiertokapula_`. Jos tililläsi on useita kohteita, jokainen on oma laitteensa ja sen nimessä on katuosoite.

| Entiteetti | Tila |
|---|---|
| `sensor.kiertokapula_seuraava_tyhjennys` | Seuraava päivä, jona jokin astia tyhjennetään. Attribuutissa `next_bins` ovat silloin tyhjennettävät astiat ja attribuutissa `bins` kaikkien astioiden tiedot. |
| `sensor.kiertokapula_paivia_tyhjennykseen` | Päivien määrä, `0` = tänään |
| `binary_sensor.kiertokapula_tyhjennys_tanaan` | `on` tyhjennyspäivänä |
| `binary_sensor.kiertokapula_tyhjennys_huomenna` | `on` tyhjennystä edeltävänä päivänä |
| `calendar.kiertokapula_tyhjennykset` | Koko päivän tapahtuma jokaisesta tyhjennyksestä |
| `event.kiertokapula_siirtynyt_tyhjennyspaiva` | Aika, jolloin siirto viimeksi huomattiin. Attribuutissa `moves` ovat astiat sekä vanhat (`from`) ja uudet (`to`) päivät. |
| `sensor.kiertokapula_sekajate_240_l` | Astian seuraava tyhjennys. Attribuutissa `dates` ovat kaikki tiedossa olevat päivät ja attribuutissa `moved_dates` niistä siirtyneet. |
| `sensor.kiertokapula_sekajate_240_l_edellinen_tyhjennyspaiva` | Edellinen tyhjennyspäivä. Asiakasnetti ei yleensä vahvista tyhjennystä, joten tämä on aikataulun mukainen päivä. |
| `sensor.kiertokapula_sekajate_240_l_tyhjennyksen_hinta` | Asiakasnetin ilmoittama hinta. Oletuksena pois päältä. |

Perusmaksut ja päättyneet sopimukset jätetään pois. Jos asiakasnetti ei kerro jotakin tietoa, tila on `tuntematon`. Jos asiakasnetti ei vastaa, entiteetit käyttävät viimeksi haettuja päiviä niin kauan kuin niitä riittää.

## Kojelautakortti

Kortti asentuu integraation mukana, eikä sitä tarvitse lisätä resursseihin. Valitse kojelaudalla **Lisää kortti → Kiertokapula** tai käytä YAML:ia:

```yaml
type: custom:kiertokapula-card
view: overview
```

| Yleiskuva, `overview` | Kalenteri, `calendar` |
|---|---|
| <img src="docs/images/card-overview.png" alt="Yleiskuva" width="380"> | <img src="docs/images/card-calendar.png" alt="Kalenterinäkymä" width="380"> |
| **Lista, `list`** | **Tiivis, `compact`** |
| <img src="docs/images/card-list.png" alt="Listanäkymä" width="380"> | <img src="docs/images/card-compact.png" alt="Tiivis näkymä" width="380"> |

Kun tyhjennyspäivä on siirtynyt, jokainen näkymä kertoo myös alkuperäisen päivän. Kalenterissa vanha päivä on yliviivattu ja uusi korostettu:

<img src="docs/images/card-moved.png" alt="Siirtynyt tyhjennyspäivä kortin kaikissa näkymissä" width="760">

Kuvissa on esimerkkitietoja.

| Asetus | Oletus | Selitys |
|---|---|---|
| `view` | `overview` | `overview`, `list`, `calendar` tai `compact` |
| `entity` | löydetään itse | Seuraavan tyhjennyksen sensori. Valitse se, jos tililläsi on useita kohteita. |
| `title` | Jätehuolto | Otsikko. Tyhjä `""` piilottaa sen. |
| `max_items` | `10` | Listanäkymän rivien enimmäismäärä |
| `date_format` | `profile` | `profile` = Home Assistant -profiilin mukaan, tai `D.M.YYYY`, `DD.MM.YYYY`, `DD/MM/YYYY`, `YYYY-MM-DD` |
| `show_interval` | `true` | Näyttää tyhjennysvälin yleiskuvassa |
| `show_previous` | `true` | Näyttää edellisen tyhjennyspäivän yleiskuvassa |
| `show_price` | `false` | Näyttää tyhjennyksen hinnan yleiskuvassa |

Kaikki asetukset löytyvät myös kortin muokkausnäkymästä. Kortti on suomeksi tai englanniksi.

## Muistutus puhelimeen

[![Tuo automaatiopohja](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-kiertokapula%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiertokapula%2Femptying_reminder.yaml)

1. Paina painiketta ja tuo [automaatiopohja](blueprints/automation/kiertokapula/emptying_reminder.yaml).
2. Luo siitä automaatio ja valitse sensori **Seuraava tyhjennys** sekä puhelimesi.
3. Valitse, montako päivää ennen ja mihin aikaan muistutus tulee. Oletus on edellisenä päivänä kello 18.

Muistutus on esimerkiksi "Huomenna tyhjennetään: Sekajäte 240 l. Ehdit vielä viedä roskat." Lopputekstiä voi muuttaa automaation asetuksissa.

Jos otit pohjan käyttöön ennen versiota 0.2.2, hae uusi teksti näin: **Asetukset → Automaatiot ja skenaariot → Mallipohjat**, avaa pohjan valikko ja valitse **Tuo mallipohja uudelleen**.

Saman voi tehdä myös itse YAML:lla:

```yaml
alias: Jäteastian tyhjennys huomenna
triggers:
  - trigger: time
    at: "18:00:00"
conditions:
  - condition: state
    entity_id: binary_sensor.kiertokapula_tyhjennys_huomenna
    state: "on"
actions:
  - action: notify.notify
    data:
      title: Jäteastian tyhjennys
      message: >
        Huomenna tyhjennetään:
        {{ state_attr('binary_sensor.kiertokapula_tyhjennys_huomenna', 'bins') | join(', ') }}.
        Ehdit vielä viedä roskat.
```

## Ilmoitus siirtyneestä päivästä

[![Tuo automaatiopohja](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-kiertokapula%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiertokapula%2Femptying_moved.yaml)

1. Paina painiketta ja tuo [automaatiopohja](blueprints/automation/kiertokapula/emptying_moved.yaml).
2. Luo siitä automaatio ja valitse tapahtuma **Siirtynyt tyhjennyspäivä** sekä puhelimesi.

Ilmoitus on esimerkiksi "Sekajäte 240 l: ti 29.12.2026 → ke 30.12.2026".

Asiakasnetti ei kerro siirroista, joten integraatio vertaa päiviä edelliseen hakuun. Ennen asennusta siirretyistä päivistä ei siksi tule ilmoitusta. Peruttu tyhjennys ja oma keskeytys eivät ole siirtoja.

Saman voi tehdä myös itse YAML:lla:

```yaml
alias: Tyhjennyspäivä siirtyi
triggers:
  - trigger: state
    entity_id: event.kiertokapula_siirtynyt_tyhjennyspaiva
    not_to: [unknown, unavailable]
conditions:
  # Vanha tapahtuma palautuu uudelleenkäynnistyksessä. Siitä ei ilmoiteta.
  - condition: template
    value_template: "{{ (now() - as_datetime(trigger.to_state.state)).total_seconds() < 60 }}"
actions:
  - action: notify.notify
    data:
      title: Tyhjennyspäivä siirtyi
      message: >
        {% for move in trigger.to_state.attributes.moves %}
        {{ move.name }}: {{ move['from'] }} → {{ move['to'] }}
        {% endfor %}
```

## Tietolähde

Tiedot tulevat [Kiertokapulan asiakasnetistä](https://asiakasnetti.kiertokapula.fi) omilla tunnuksillasi. Integraatio käyttää samoja osoitteita kuin asiakasnetin verkkosivu. Niitä ei ole dokumentoitu, joten ne voivat muuttua ilman ilmoitusta. Tiedot haetaan taustalla 12 tunnin välein. Viimeisin onnistunut haku tallennetaan Home Assistantiin, joten päivät näkyvät heti käynnistyksen jälkeen ja myös silloin, kun asiakasnetti ei vastaa. Tiedot kuuluvat sinulle ja Kiertokapulalle.

Kiertokapulan päivät saa Home Assistantiin myös [Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule) -integraatiolla, joka tukee satoja jäteyhtiöitä. Tämä integraatio on tehty vain Kiertokapulalle: siinä on suomenkielinen käyttöönotto, oma kortti, tyhjennyskalenteri ja astiakohtaiset tiedot.

## Vianetsintä

| Ongelma | Mitä tehdä |
|---|---|
| "Käyttäjätunnus tai salasana on väärin" | Kokeile samoja tunnuksia [asiakasnetissä](https://asiakasnetti.kiertokapula.fi). Suomi.fi-tunnistautuminen ei riitä. |
| "Asiakasnettiin ei saatu yhteyttä" | Yritä hetken päästä uudelleen. |
| Astiasta näkyy vain seuraava päivä | Asiakasnetti ei antanut astian muita päiviä. |
| Kortti ei näy | Päivitä selain tyhjentäen välimuisti (Ctrl+F5) tai käynnistä mobiilisovellus uudelleen. |

Virheilmoitukseen voi liittää diagnostiikan: valikko (⋮) → **Lataa diagnostiikka**. Tunnukset, asiakasnumero ja osoite eivät ole siinä mukana.

## Poistaminen

1. Poista Kiertokapula-kortit kojelaudoilta ja automaatiopohjasta tehdyt automaatiot.
2. **Asetukset → Laitteet ja palvelut → Kiertokapula**: valikko (⋮) → **Poista**.
3. Poista integraatio Marketplacesta. Jos asensit sen käsin, poista kansio `config/custom_components/kiertokapula`.
4. Käynnistä Home Assistant uudelleen.

## In English

Shows when your waste bins are emptied, for customers of Kiertokapula in Finland. You get the next emptying day, sensors for each bin, a calendar, a dashboard card with four views (`custom:kiertokapula-card`) and blueprints for a reminder and for a notification when an emptying day is moved. Install it from the Home Assistant Marketplace (**Settings → Marketplace**, search for Kiertokapula; Home Assistant 2026.3 or newer) and restart. Then add it under **Settings → Devices & services → Add integration → Kiertokapula** and log in with your account of the customer portal. Suomi.fi identification does not work here. This is an unofficial project, not affiliated with Kiertokapula Oy. It reads the undocumented addresses behind the portal, which may change without notice.

## Kehitys

```bash
pip install -r requirements_test.txt
pytest
```

## Tuki

Lisää integraatioita ja puhelinsovelluksia: [Kulppa Labs](https://www.kulppalabs.fi/home-assistant/).

Jos löydät virheen tai sinulla on idea, avaa [issue](https://github.com/PilcQ/ha-kiertokapula/issues). Jos integraatio on sinulle hyödyllinen, voit tarjota kahvit:

<a href="https://www.buymeacoffee.com/pilcq"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-pilcq-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>

## Lisenssi

Koodi: [MIT](LICENSE).
