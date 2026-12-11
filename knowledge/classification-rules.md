# Classification rules
Version: 0.1 | Prototyypin omat säännöt, eivät kaupungin virallista luokitusta.

## Aihe (category)
| Tunniste | Merkitys |
|---|---|
| infrastructure | Kadut, valaistus, puistot, kunnossapito |
| public_transport | Joukkoliikenne |
| library_culture | Kirjasto- ja kulttuuripalvelut |
| education | Opetus ja varhaiskasvatus |
| digital_services | Verkkopalvelut ja saavutettavuus |
| environment | Roskaantuminen ja ympäristö |
| general | Muu selvästi tavallinen palaute |
| formal_matter | Mahdollinen virallinen yhteydenotto |
| mixed | Useita aiheita, jotka edellyttävät erillistä käsittelyä |
| unknown | Puutteellinen tai epäselvä tieto |

## Tarkoitus (intent)
question, praise, complaint, improvement, defect_report, formal_request, mixed, unknown.

## Kiireellisyys (urgency)
- emergency: ilmoitettu välitön hengen tai terveyden vaara. Älä jätä tavalliseen palautekäsittelyyn; Suomessa hätätilanteessa 112. Tämä on yleinen turvallisuussääntö, ei kaupungin palvelulupaus.
- high: selvä mahdollinen turvallisuusriski ilman ilmoitettua välitöntä hätätilannetta; ihmisen arvio.
- normal: tavallinen palaute ilman havaittua välitöntä riskiä.
- unknown: ei riittävästi tietoa kiireellisyyden arviointiin.

## Kanava (channel)
- feedback_service: tavallinen palaute, lähdetuki S1 tai S2.
- registry: nimenomainen lakisääteinen muistutus, kantelu tai oikaisuvaatimus; lähdetuki S1 tai S2. Ei oikeudellista ratkaisua.
- emergency_services: ilmoitettu välitön hätätilanne (yleinen turvallisuussääntö).
- manual_review: epäselvä, puutteellinen tai tietosuojan kannalta ongelmallinen syöte, jolle ei ole turvallisesti perusteltua kanavaa.

## Päätösjärjestys
1. Välitön turvallisuusriski ohittaa tavallisen luokittelun.
2. Tietosuojariski: älä toista tunnisteita; merkitse riskitaso. Jos turvallista käsittelykanavaa ei pystytä perustelemaan, käytä manual_review.
3. Virallinen asia: tunnista mahdollinen virallinen yhteydenotto; epäselvässä tilanteessa ihmisen arvio.
4. Määrittele aihe, tarkoitus ja kanava. Mixed-luokassa kuvaa aiheet tiivistelmässä.
5. Merkitse lähdetuki ja epävarmuudet. Jos lähteet puuttuvat, älä keksi vastuuyksikköä.
6. Kaikki tulokset odottavat ihmisen tarkistusta. Ei ulkoisia toimintoja.
