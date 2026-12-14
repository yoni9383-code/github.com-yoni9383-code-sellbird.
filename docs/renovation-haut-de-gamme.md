# Sellbird pour la rénovation intérieure haut de gamme

Ce guide met Sellbird au service d'une entreprise de rénovation intérieure
haut de gamme : trouver les **prescripteurs** qui confient des chantiers, lire
leur site pour savoir pourquoi ils auraient besoin de vous, leur écrire en
français dans le bon registre et répondre aux demandes des particuliers.

## Pourquoi les prescripteurs, et pas les particuliers

- **La loi.** En France, un e-mail de prospection à un particulier exige son
  accord préalable (CPCE, article L34-5 ; CNIL). Entre professionnels, un
  e-mail lié à la profession du destinataire est permis, à condition de
  s'identifier et de permettre de s'y opposer. Sellbird ajoute votre adresse
  postale et une phrase de désinscription sous chaque premier e-mail, et
  Precleared vérifie chaque adresse avant le premier envoi.
- **Le métier.** Un client haut de gamme choisit son rénovateur sur
  recommandation : son architecte d'intérieur, l'agence qui lui a vendu le
  bien, sa conciergerie. Un seul prescripteur gagné, ce sont plusieurs
  chantiers par an.

Les particuliers arrivent par le formulaire de votre site : Sellbird lit la
notification, crée la fiche et prépare une réponse qui attend votre accord
(voir [inbound-leads.md](inbound-leads.md)).

## Mise en route (10 minutes)

```bash
sellbird preset apply renovation-haut-de-gamme
```

La commande écrit `sellbird.local.yaml` (vos réglages) et
`skills/email_rules.md` (le style d'écriture). Elle ne remplace jamais vos
propres fichiers sans `--force`, et garde alors une copie datée.

Puis :

1. **Remplissez les champs entre crochets** listés par la commande : votre
   prénom, votre entreprise, votre adresse d'envoi, votre adresse postale.
   Tant qu'il en reste un, `sellbird run` demande la configuration, et aucun
   e-mail qui en contient un ne peut partir.
2. **Confirmez les signaux** affichés par la commande
   (`sellbird signals --confirm ...`). Sellbird ne collecte rien sans votre
   accord.
3. **Choisissez vos villes** dans `icp.geography` et `icp.geo_coordinates`
   (centre et rayon en km).
4. **Connectez la boîte d'envoi**, de préférence un domaine secondaire
   (par exemple `votre-entreprise-renovation.fr`) préchauffé deux semaines :
   `sellbird inboxes`, puis `sellbird warmup`.

## Qui Sellbird trouve

**Où.** Les beaux quartiers de Paris (1er au 8e, 16e, 17e) et les communes
haut de gamme d'Île-de-France : Neuilly, Levallois, Boulogne, Saint-Cloud,
Garches, Vaucresson, Marnes-la-Coquette, Sèvres, Ville-d'Avray, Meudon,
Rueil-Malmaison, Sceaux, Versailles, Le Chesnay, Saint-Germain-en-Laye,
Le Vésinet, Chatou, Croissy, Maisons-Laffitte, Louveciennes, Bougival,
Vincennes, Saint-Mandé, Nogent, Le Perreux, Saint-Maur, Enghien,
Montmorency, Fontainebleau. Puis Israël (voir plus bas). Chaque zone est un
cercle dans `icp.geo_coordinates` ; ajoutez-en ou retirez-en librement.

Sur la source gratuite (OpenStreetMap), sans compte ni clé :

| Recherche (`icp.industries`) | Ce que la carte renvoie |
|---|---|
| architecte d'intérieur, décorateur | studios de décoration et d'architecture intérieure |
| architecte | cabinets d'architecture |
| agence immobilière, immobilier | agences immobilières |
| hôtel de luxe, hôtel 5, hôtel 4, boutique hotel | hôtels classés 4 ou 5 étoiles |
| conciergerie, syndic, gestion locative | gestionnaires de biens |
| gestion de patrimoine | conseillers en gestion de patrimoine |
| notaire | études notariales |
| cuisiniste, salle de bain, carrelage, parquet, luminaire | showrooms partenaires |
| ébéniste, menuisier | artisans pour votre réseau de sous-traitance |

La carte ne recense que les adresses physiques : pour un volume plus large,
une source payante (DataForSEO, environ 0,37 $ les 1 000 résultats) cherche
sur Google avec les variantes de `icp.keyword_variants`.

## Ce que Sellbird lit sur leur site (gratuit)

| Signal | Ce qu'il dit | L'angle de l'e-mail |
|---|---|---|
| `RENOVATION_LISTINGS` | l'agence propose des biens « à rénover », « travaux à prévoir » | une estimation écrite des travaux pour que l'acquéreur signe |
| `HIGH_VALUE_LISTINGS` | le prix le plus élevé affiché (1 M€ et plus : votre clientèle) | ses acquéreurs sont vos clients |
| `LUXURY_POSITIONING` | le site parle « haut de gamme », « d'exception », « sur mesure » | le même registre, sans flatterie |
| `PROJECT_PORTFOLIO` | une page « Réalisations » ou « Projets » | un exécutant qui respecte leurs plans |
| `HIRING_ROLE` | recrute un conducteur de travaux, un chef de projet | leurs chantiers débordent leurs équipes |

Chaque fait trouvé est transmis au rédacteur, qui en choisit un seul pour
ouvrir l'e-mail. Un signal absent n'est jamais présenté comme un fait.

## Ce que Sellbird écrit

Les règles de `skills/email_rules.md` (que vous pouvez modifier) :
vouvoiement, 40 à 70 mots, un fait vrai, ce qu'il change pour eux, votre
offre en une question. Trois e-mails au plus ; les relances s'arrêtent dès
une réponse, un rendez-vous ou une demande de désinscription. Les formules
creuses (« Je me permets de vous contacter », « J'espère que vous allez
bien ») sont refusées par le contrôle automatique, comme les tirets entre
deux mots et les points d'exclamation.

Par défaut, chaque e-mail attend votre accord dans le tableau de bord
(Outbound, puis « Waiting for you »).

## Vos offres de premier contact

Dans `product.offer.entry` (une seule à la fois ; les autres sont dans
`entry_ideas`) :

- une estimation écrite et gratuite des travaux pour l'un de leurs biens,
  sous 72 heures (agences immobilières) ;
- la visite d'un chantier en cours, dans leur quartier (architectes,
  décorateurs) ;
- un dossier de six chantiers récents avec budgets et délais réels
  (hôtels, conciergeries, gestion de patrimoine).

Ne proposez que ce que vous pouvez livrer à chaque fois.

## Israël : le triangle Ashdod – Netanya – Jérusalem

Le modèle cherche aussi en Israël, dans toute la zone entre Netanya au
nord, Ashdod au sud et Jérusalem à l'est (Tel Aviv, Herzliya, Ra'anana,
Petah Tikva, Rishon LeZion, Modi'in, Beit Shemesh...). La zone est un
polygone dans `icp.geo_coordinates` : `"poly: lat lng; lat lng; ..."`.
Vous pouvez en déplacer les coins, ou en ajouter.

- **Les francophones d'abord.** Le signal `FRENCH_SPEAKING` repère les
  studios et agences qui parlent français : site en français, version
  française du site, ou « on parle français » / « דובר צרפתית ». Avec
  `writer.priority_signals: [FRENCH_SPEAKING]`, Sellbird leur écrit avant
  les autres, et en français. Les israéliens viennent ensuite, en hébreu
  ou en anglais selon leur site.
- **Les sites en hébreu sont lus** : « יוקרתי », « לשיפוץ », « דורש
  שיפוץ », les prix en shekels (₪, ש"ח, « 6.5 מיליון »), la page
  « פרויקטים ». Les recherches sur la carte acceptent aussi l'hébreu
  (« אדריכלות פנים », « מלון בוטיק », « תיווך »).
- **La semaine israélienne** : les e-mails partent du dimanche au jeudi,
  aux heures de bureau d'Israël.

### La loi (à faire valider par un avocat israélien)

La loi israélienne sur les communications (article 30A, dite « loi
anti-spam ») exige l'accord préalable du destinataire, même entre
professionnels. Elle permet une seule exception : un message à une
entreprise pour lui demander si elle accepte de recevoir de la publicité.
L'amende peut atteindre 1 000 ₪ par e-mail, sans avoir à prouver un
préjudice. Sellbird applique donc, pour toute adresse en `.il` ou toute
entreprise située en Israël :

- **un seul e-mail** : les relances sont annulées ;
- **« פרסומת: » au début de l'objet**, ajouté automatiquement ;
- votre adresse et la phrase de désinscription en bas, comme en France.

La vérification Precleared ne couvre pas Israël ; elle reste active pour
la France. Ces règles se désactivent dans `compliance.israel` (`enabled:
false`), mais seulement si un avocat vous dit que c'est sans risque.
Quand quelqu'un répond « oui », il a donné son accord : la conversation
peut continuer normalement.

Conseil : utilisez une boîte d'envoi et un domaine distincts pour Israël,
pour que la réputation de chaque pays reste séparée.
