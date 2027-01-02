"""Flere varer i «Alle varer» fra NorgesGruppens åpne produktsøk (samme offentlige søk som meny.no,
spar.no og joker.no bruker i nettbutikken). Ingen innlogging, ingen nøkkel.

Lagres i extra.json under nøkkelen "ng": {ean: {n, b, k, i, c, p: {butikk: pris}, d}} og flettes inn
i alle.json av scripts/extra.py (slik at varene overlever neste Kassalapp-kjøring).
Prisen er vanlig pris (ikke kampanjepris). Tempo: maks ~1 forespørsel per sekund.
"""
import json, os, re, sys, time, datetime, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
import extra as X

UA = 'MinHandlelisteBot/1.0 (privat handleliste-app; +https://github.com/Teskeland/ukens-tilbud)'
API = 'https://platform-rest-prod.ngdata.no/api/episearch/{cid}/products'
CHAINS = [1300, 1210, 1220, 1270]  # kjede-id-er; navnet leses fra bildestien (…/meny), ellers ved prissammenligning (kjenn_igjen)
WANT = ('meny', 'spar', 'joker')
MAX_REQ = int(os.environ.get('NG_REQ', '2400'))
TIME_LIMIT = int(os.environ.get('NG_TIME', str(45 * 60)))
PAGE = 100
TERMS = '''melk lettmelk kefir yoghurt skyr kesam rømme fløte smør margarin ost gulost brunost hvitost kremost
egg brød grovbrød loff rundstykker knekkebrød lefse tortilla pølse skinke salami leverpostei kaviar makrell
syltetøy peanøtt sjokoladepålegg honning banan eple appelsin klementin pære druer bær tomat agurk paprika salat
løk hvitløk potet gulrot brokkoli blomkål kål avokado sitron sopp frukt grønnsaker kjøttdeig karbonadedeig
kylling kyllingfilet svinekjøtt biff entrecote koteletter bacon kjøttkaker medisterkaker karbonader laks torsk
sei fiskekaker fiskepinner reker tunfisk sild pizza lasagne taco suppe saus pasta spaghetti ris nudler mel
sukker gryn havregryn müsli frokostblanding cornflakes kaffe te kakao juice saft brus vann energidrikk øl
sjokolade godteri chips nøtter kjeks kake is frossen krydder salt pepper buljong olje eddik ketchup sennep
majones dressing hermetikk bønner mais erter oliven syltet babymat bleier dyremat hundemat kattemat
toalettpapir tørkepapir oppvask vaskemiddel tøyvask såpe sjampo tannkrem deodorant batteri lys servietter
plastposer folie bakepapir gjær bakepulver vanilje kanel kardemomme marsipan lakris pastill tyggegummi
juleribbe pinnekjøtt lutefisk riskrem pepperkaker
cottage cheese|crème fraîche|parmesan|mozzarella|feta|halloumi|camembert|brie|blåmuggost|norvegia|jarlsberg|cheddar|revet ost
smøreost|smelteost|geitost|havredrikk|soyadrikk|mandeldrikk|sjokolademelk|iskaffe|pudding|risgrøt|rømmegrøt|fruktyoghurt|proteinyoghurt|drikkeyoghurt
pitabrød|hamburgerbrød|pølsebrød|baguette|ciabatta|focaccia|croissant|boller|skolebrød|wienerbrød|muffins|polarbrød|lomper|riskaker|kavring|flatbrød|naan|glutenfri
prim|servelat|fårepølse|spekeskinke|roastbeef|rekesalat|italiensk salat|rødbetsalat|sursild|røkelaks|gravlaks|makrell i tomat|hummus|pesto|guacamole|tapenade|marmelade|nugatti|tahini
jordbær|bringebær|blåbær|druer|mango|ananas|kiwi|melon|vannmelon|lime|grapefrukt|plomme|nektarin|granateple|dadler|rosiner|tørket frukt|fiken
isbergsalat|ruccola|spinat|babyspinat|selleri|purre|vårløk|rødløk|sjalottløk|squash|aubergine|sukkererter|asparges|rødbete|kålrot|pastinakk|rosenkål|grønnkål|søtpotet|ingefær|chili|koriander|basilikum|persille|dill|timian
svinefilet|ytrefilet|indrefilet|lammelår|fårikål|lammekoteletter|grillpølser|wienerpølser|hamburger|kebab|pulled pork|kyllinglår|kyllingvinger|kalkun|and|reinsdyr|elg|vossakorv|spareribs|nakkekoteletter|grillben
ørret|kveite|steinbit|hyse|uer|krabbe|blåskjell|scampi|kreps|fiskegrateng|fiskeboller|fiskeburger|plukkfisk|seibiff|klippfisk|ansjos|sardiner
couscous|bulgur|quinoa|linser|kikerter|kidneybønner|makaroni|tagliatelle|penne|fusilli|basmatiris|jasminris|risotto|grøtris|byggryn|semulegryn|maismel|potetmel|maizena|havsalt|sukkererstatning|melis|brunt sukker|sirup|lønnesirup|agave
tomatpuré|hakkede tomater|kokosmelk|soyasaus|fiskesaus|chilisaus|sweet chili|curry|karri|wok|nudelsuppe|grønnsaksuppe|brun saus|bearnaise|hollandaise|tacosaus|salsa|tacolefser|tacoskjell|sriracha|bbq saus|aioli|remulade|soltørket tomat|artisjokk|kapers|sylteagurk|jalapeno|surkål|rødkål|tyttebær
paprikapulver|oregano|spisskummen|gurkemeie|grillkrydder|taco krydder|nellik|muskat|laurbær|rosmarin|hvitløkspulver|sesamfrø|chiafrø|linfrø|solsikkefrø|gresskarkjerner|mandler|cashewnøtter|valnøtter|peanøtter|pistasj|pinjekjerner
appelsinjuice|eplejuice|tranebær|smoothie|iste|cola|pepsi|fanta|sprite|solo|mineralvann|farris|tonic|ginger ale|alkoholfri|cider|filterkaffe|kaffekapsler|kaffebønner|pulverkaffe|grønn te|urtete|proteinshake|proteinbar
melkesjokolade|mørk sjokolade|smågodt|lakris|karameller|seigmenn|potetgull|popcorn|tortillachips|saltstenger|iskrem|ispinner|sorbet|digestive|havrekjeks|cookies|vafler|kakemiks|brownie|pannekaker|kakepynt|gelatin|gele|vaniljesaus|kokesjokolade|kokosmasse
frosne grønnsaker|frosne bær|pommes frites|potetbåter|rösti|vårruller|pytt i panne|kyllingnuggets|falafel|tofu|vegetar|vegansk
barnegrøt|barnemat på glass|klemmepose|morsmelkerstatning|våtservietter|truser bleier|kattesand|hundegodbit|fuglemat
oppvasktabletter|oppvaskmaskin salt|grønnsåpe|klorin|rengjøring|vindusspray|avløpsåpner|skyllemiddel|flekkfjerner|svamp|oppvaskbørste|kluter|avfallspose|fryseposer|brødposer|plastfolie|aluminiumsfolie|muffinsformer|kaffefilter|gummihansker|lyspære|telys|fyrstikker|tennbriketter
balsam|dusjsåpe|håndsåpe|bodylotion|ansiktskrem|solkrem|barberhøvel|barberskum|bind|tamponger|truseinnlegg|bomullspads|q-tips|tannbørste|tanntråd|munnskyll|hårspray|voks hår|leppepomade|plaster|paracet|vitamin|omega 3|magnesium|kondomer
skyr vanilje|laktosefri|matfløte|kremfløte|seterrømme|lettrømme|tzatziki|manchego|gruyere|gorgonzola|ricotta|mascarpone|burrata|chevre|pultost|gamalost|kvarg|smoothie barn|overnight oats
rugbrød|surdeigsbrød|fullkornbrød|havrebrød|sandwichbrød|toast|bagel|kanelboller|donut|eplekake|sjokoladekake|gulrotkake|ostekake|sukkerbrød|tebrød|hvetekake|potetlefse|wraps
chorizo|pepperoni|mortadella|bresaola|prosciutto|fenalår|morrpølse|kokt skinke|hamburgerrygg|kalkunfilet pålegg|kyllingpålegg|eggesalat|italiensk|pate|reker i lake|crabsticks|torskerogn|svolværpostei|ansjospostei
reddik|nepe|jordskokk|fennikel|stangselleri|minimais|edamame|alfalfa|spirer|mynte|salvie|gressløk|sitrongress|portobello|sjampinjong|aromasopp|pasjonsfrukt|papaya|pomelo|satsuma|stjernefrukt|fersken|aprikos|fersk pasta
kjøttboller|lammestek|lammefilet|svinenakke|svineknoke|pannekjøtt|grytekjøtt|strimlet|carpaccio|okserull|lapskaus|får i kål|raspeballer|komle|fleskepannekake|leverkaker|blodpudding|kjøttgryte|kyllinglasagne|suppe fersk|ferdigrett
lakseburger|sushi|calamari|akkar|muslinger|røkt makrell|røkt ørret|røkt sild|torsk loin|fiskesuppe|bacalao|boknafisk|tørrfisk|lyr|breiflabb|rødspette
tagine|garam masala|tikka|korma|teriyaki|hoisin|østerssaus|worcester|tabasco|chimichurri|miso|wasabi|nori|risnudler|eggnudler|rispapir|ramen|tempura|panko|griljermel|brødrasp|polenta|rugmel|speltmel|hvetemel|mandelmel|havremel|tapioka|natron|eggehvite|valmuefrø|granola|puffet|grøt|fiber
mozell|villa|eplemost|husholdningssaft|solbærsirup|ingefærshot|kombucha|red bull|monster|battery|burn|powerade|gatorade|isbre|imsdal|bonaqua|olden|7up|dr pepper|julebrus|alkoholfritt øl|alkoholfri vin|gløgg|kaffefilter|espresso|nescafe|rooibos|chai|matcha|oboy
kvikk lunsj|stratos|smil|daim|snickers|mars|twix|kitkat|japp|troika|firkløver|hobby|m&m|maltesers|haribo|nidar|brynild|malaco|marshmallows|geisha|lindt|ferrero|anton berg|doc|läkerol|fisherman|stimorol|ostepop|cheez|sørlandschips|pringles|kettle|nacho|riskjeks|ballerina|maryland|oreo|bixit|sjokoladekjeks|kransekake|krumkaker|goro|sandkaker|sirupssnipper
grandiosa|big one|calzone|minipizza|pizzabunn|pizzasaus|pizzaost|piroger|dumplings|spareribs fryst|frosne erter|frossen spinat|wokgrønnsaker|løvstek|frossen fisk|crispy|is boks|diplom|hennig olsen|ben jerry|magnum|isbåt
omo|milo|blenda|comfort|neutral|zalo|sun|finish|jif|ajax|domestos|lano|palmolive|dove|nivea|head shoulders|sterilan|rexona|axe|colgate|solidox|zendium|oral-b|listerine|gillette|always|libresse|tena|libero|pampers|lambi|serla|torky|lotus|kleenex|toalettrens|dorull|gulvvask|møbelpolish|tøyrens|stålull|mopp|feiebrett
whiskas|sheba|friskies|felix|pedigree|royal canin|purina|eldorado|first price|folkets|jacobs utvalgte|vilje|toro|mills|stabburet|nora|rieber|santa maria|heinz|knorr|barilla|maggi|old el paso|idun|hp saus|freia|tine|q-meieriene|synnøve|prior|gilde|finsbråten|findus|mesterbakeren|bakehuset|wasa|sætre|gjende|møllerens|regal|axa|kelloggs|nestle|semper|hipp|ella
lettmelk ekstra lett|skummet melk|kulturmelk|ridderost|port salut|noblesse|sprett|go morgen|eggerøre|frittgående egg|økologiske egg|fiberbrød|bestemors brød|bakeoff|frokostblandinger|special k|coco pops|kalkunbryst|rullepølse|medisterdeig|kyllingpølse|vingeklubber|sennepssild|vossafår|fiskemat|bakepotet|kokepotet|salatmiks|plommetomater|isbergsalat|pink lady|granny smith|limer|mayones|zoégas|joh johannson|ali kaffe|bris|vaskepulver|flytende vaskemiddel|sunlight|arla|president
roma|buer|troll|smak|kos|viking|quick|lea|s&w|vaag|minde|jozo|maku|fini|eriks|toms|delikat|olw|aunt mabels|idun|petti|kvelde|petterøe|isbjørn is|winiary|natural & easy|nick & johnny|nøgne ø|poppa|bare bra|duracell|gartner|solina|proteinfabrikken|corny|nordthy|lee kum kee|polly|the nuts company|chupa chups|l'or|lutti|bakeverket|nutrifree|clever cat|fishermans friend|granoro|nitedals|wawel|monin|haagen dazs|valdres kjøtt|juiceriet|green choice|latz|aulie|staur fjellbakeri|vita hjertego|ostegården|rekedal|gimoka|dumpling|hamar|everyday|define|mam
marinade|glaze|glasur|potetmos|fløtepoteter|gratinert|potetsalat|coleslaw|pesto rosso|tapenade|hummus|guacamole|rømmedressing|caesar|dressing|vinaigrette|balsamico|rapsolje|solsikkeolje|sesamolje|trøffel|majones|pommes frites saus|hamburgerdressing|sort hvitløk|syltet|chutney|relish|cornichons|oliven
kikerter|linser|bønner|bulgur|quinoa|couscous|risotto|basmati|jasminris|fullkornspasta|penne|fusilli|tagliatelle|gnocchi|tortellini|ravioli|cannelloni|makaroni|glutenfri|havregryn lettkokt|bygg|maizena|bakepulver|gjær|melis|brunt sukker|sirup|agave|stevia|vaniljesukker|marsipan|nonstop|kokos|rosiner|dadler|aprikoser tørket|svisker|fiken
burger|hamburgerbrød|pølsebrød|lomper|baguette|ciabatta|focaccia|pitabrød|naan|croissant|wienerbrød|muffins|julekake|lussekatt|pepperkaker|flatbrød|polarbrød|kavring|skonrok|smørbukk|kjeks ost|kanel|kardemomme|ingefær|timian|basilikum|persille|dill|koriander|chili|sitronpepper|allspice|karve
kjøttpølse|wienerpølse|grillpølse|julepølse|medisterpølse|ribbe|pinnekjøtt|juleskinke|svor|kalkun|and|reinsdyr|hjort|vilt|elg|okse|indrefilet|ytrefilet|høyrygg|nakkekoteletter|spekeskinke|spekepølse|roastbeef|sylte|leverpostei ovnsbakt|bogskinke|servelat|kyllinglår|kyllingvinger|kyllingklubber|hel kylling|kyllinglårfilet|kyllingburger
gravlaks|røkelaks|ørret|lutefisk|klippfisk|hyse|kveite|steinbit|uer|fiskegrateng|fiskeburger|fiskeboller|fiskepudding|scampi|krabbe|blåskjell|kamskjell|hummer|ansjos|sardiner|kaviar mix|makrell i tomat|rogn
norvegia|jarlsberg|synnøve gulost|cheddar|mozzarella|parmesan|brie|camembert|blåmuggost|fetaost|halloumi|cottage cheese|smøreost|philadelphia|revet ost|geitost|prim|biola|cultura|iskaffe|sjokolademelk|havremelk|soyamelk|mandelmelk|risgrøt|rislunsj|gresk yoghurt|pudding|panna cotta|kvikk yoghurt|go morgen|laktosefri melk|meierismør|brelett|bremykt|melange
nektar|smoothie bær|sitronsaft|limesaft|fun light|lerum|toddy|tyrkisk pepper|mokka|decaf|cappuccino|latte|kapsler dolce gusto|nespresso|teposer|earl grey|kamille|lager øl|ipa|pilsner|hansa|ringnes|aass|mack|frydenlund|lettøl|sukkerfri brus|schweppes|urge|tab|mountain dew|nocco|celsius|vitaminvann|protein
sjokoladeplate|konfekt|kong haakon|julesjokolade|marsipangris|tyggegummi|pastiller|halspastiller|vingummi|skumgodteri|salt lakris|dent|extra tyggegummi|new energy|melkerull|walters mandler|lohengrin|crispo|trail mix|peanøttsmør|kikertsnacks|maiskaker|maarud|kims|totenflak|skruer|dip mix
julenisse|servietter|papptallerken|engangsglass|bakepapir|matpapir|stearinlys|kubbelys|gravlys|batterier|superlim|teip|skosverte|lofilter|støvsugerpose|kost|bøtte|håndoppvask|glansemiddel|maskinrens|kalkfjerner|universalspray|desinfeksjon|insektspray|luftfrisker|tørkerull|toalettpapir|lommetørklær|ansiktsservietter|wc
tannkrem|tannpasta|deodorant|shampoo|hårfarge|hårgele|håndkrem|ansiktsrens|sminkefjerner|neglelakk|mascara|foundation|intimsåpe|babyolje|bleier|babyshampo|barnetannkrem|tåteflaske|smokk|ibux|nesespray|hostesaft|kompress|sportstape|elektrolytt|d-vitamin|tran|jern|multivitamin
kattemat våtfôr|kattemat tørrfôr|hundemat|hundefôr|tyggebein|hamster|fuglefrø|blomsterjord|gjødsel|buketter|roser|tulipan|amaryllis|julestjerne|orkide|potteplante|grillkull|briketter|lighter|snus|general|skruf|velo|zyn|sigaretter|bok|magasin|leker|ladekabel|hodetelefoner|strømpebukse|sokker|truse
blomkålris|grønnkål|kinakål|spisskål|ruccola|babyspinat|isbergsalat|hjertesalat|romanosalat|vårløk|rødløk|sjalottløk|purre|søtpotet|mandelpotet|amandine|rødbeter|pastinakk|sellerirot|aubergine|squash|mais|asparges|sukkererter|bønnespirer|chilipepper|lime|mango|ananas|melon|vannmelon|kiwi|granateple|blåbær|bringebær|jordbær|bjørnebær|nektarin|plomme|grapefrukt|kokosnøtt|fruktbeger|salatblanding|suppegrønnsaker|frosne mango
coop|rema 1000|isadora|helios|kolonihagen|hindu|cacas|pierre robert|dr. oetker|grilstad|pierre-robert|fjordland|prima lavpris|meny|ringdal|osram|strøm-larsen|twinings|fiskemannen|nestlé|berthas|korn bakeri|grønn&frisk|diplom-is|orkla foods norge|schär|jordan|alpro|sprell|sushitake|holte gård|askim|rørosmeieriet|brødr ringstad|den lille nøttefabrikken|norgesmøllene|lerøy|coca-cola|loreal|united bakeries|blue dragon|albert menes|mutti|hatting|fersk&ferdig|starbucks|lofoten|iliada|oskar sylte|bjerke|fazer|grogro|oatly|huseby gaard|gastromax|friele|extra|mimea|superbra|froosh|kavli|masalamagic|gioia|trolli|røyland|epok|dr. greve|energizer|grevens|fria|isbjørn|saitaku|stange|sevan|grans|el taco truck|hoff|dr.greve|orkla|lervig|toten kjøtt|cevita|baltika|king oscar|bama|maxim|fredriks røkeri|munkholm|isklar|kedainiu|balholm|c soaps|bjerke spekemat|confecta|de cecco|nescafé|castello|chiron|anthon berg|heldiggris|vossakjøt|sørlandskjøtt|aass bryggeri|pukka|broken taco|aron mat|dogman|galåvolden|kinder|löfbergs|stranda|gode hav|den sorte havre|schous|sørlands-is|løiten|salvequick|ridderheims|det glutenfrie verksted|dansukker|peppes|den gode baker|klokk&co|garnier|sunshine delights|biopharma|prima|lipton|swizzels|kulinaris|tuborg|urkraft|ybarra|gårdsand|jæren smak|sunniva|hervik|la molisana|giform|pändy|saritas|piano|maybelline|røros|go-tan|evergood|jarritos|homlagarden|propud|cloetta|taga|apetina|nordfjord|smedstuen|lillego|safteriet|oslo raw|odense|yoplait|soulcake|holli mølle|gaea|ask gård|nestlé nan|nicks|finnmark rein|rema|baxt|negrini|jasmin|go'is hadeland|mill&mortar|røyse bærpresseri|leiv vidar|kikkoman|vestlandslefsa|somersby|baza|kryddhuset|gardsbrenneriet|dybvik|il torrione|fiks ferdig|domstein|lerstang|sukrin|solvinge|nøisom|sjokoladefryd|sigdal|7 fjell bryggeri|dr oetker|bertagni|bundaberg|rummo|sunsilk|änglamark|granarolo|sana-sol|hellmann's|clausthaler|glade|pågen|ringi|kjeldsberg|peppes pizza|synnøve finden|sildakongen|ytterøy|halmstad|sagene|kinn|neoh|toppits|caputo|chef paul|kanda|yogi tea|bergbys|nelson garden|kiddylicious|grønne folk|spar|best friend|klæbu|forest feast|tind|jerseymeieriet|vigdis rosenkilde|berentsens|fentimans|r goodly|hovelsrud|tanzi|felloni spekehus|smoothie xchange|honningcentralen|inderøy 64° nord|cape herb&spice|sopps|elda bakeri|gogreen|villbrygg|gangstad|taste of nature|lesgards|kellogg's|treateaters|l'oreal|haandbryggeriet|brisk|engerviks|nicorette|figaro|reflexprodukter norge|heineken|vetivo|weifa|klimex|bayk|sun lolly|kronenbourg|taylors of harrogate|go'vegan|rigoni di asiago|plumbo|pappa uten gluten|norrek|caj p|grahns|mere mat|mars norge|galbani|east coast|carlsberg|friggs|zeroh!|ellas|rfsu|inderøy slakteri|evanger|rørosbakern|frostachips|valsoia|halal produsenten|lovemade|super mønsj|nutrisse|barebells|ricola|sensodyne|sodastream|arendals|yums|dolce gusto|hennig-olsen is|la mote|lykki|rygge meieri|bread of the world|orkla confectionery & snacks|baxters|ben & jerry's|grønn lykke|fever-tree|bamsrudlåven|døgnvill|pataks|waldemars|almondy|thai delight|frøya|fallot|cotw kapsler|den stolte hane|blue elephant|klädesholmen|eimealt|dave & jon's|mentos
frilandsgris|storfekjøtt|lårbiff|hodekål|klementiner|bananer|sitroner|appelsiner|poteter|epler|gulrøtter|spisspaprika|plommetomat|cherrytomater|småtomater|persillerot|dijonsennep|grovsennep|honningsennep|vaniljeyoghurt|frokostyoghurt|yoghurtdrikk|juniormelk|melkedessert|byggrynslunsj|vegetarpålegg|torshovskinke|fjordskinke|gjesteskinke|kyllingkjøttboller|hønsebuljong|kyllingbuljong|oksebuljong|grønnsaksbuljong|fond|kraft|rødvinssaus|wokmiks|lasagneplater|tortiglioni|rigatoni|farfalle|linguine|orzo|spagetti|nachochips|frysepose|matboks|lynlåsposer|mikrofiberklut|kattegodbit|hundegodbiter|rørossmør|setersmør|lettsmør|kokesmør|plantemargarin|kremdessert|sjokoladepudding|karamellpudding|tilslørte bondepiker|rømmekolle|kulturmelk|skummet melk|ekstra lett|naturell|kokosyoghurt|havreyoghurt|soyayoghurt|osteskiver|baconost|rekeost|skinkeost|tubeost|mild|mager|skiver|kalkunpålegg|kyllingbryst|grillet kylling|kyllingkebab|kebabkjøtt|pulled chicken|svinedeig|lammedeig|vegetardeig|soyadeig|kjøttfri|vegetarburger|vegetarpølse|plantebasert|fiskefilet|torskefilet|laksefilet|ørretfilet|seifilet|hysefilet|sjøkreps|kokte reker|tomatsuppe|blomkålsuppe|ertesuppe|fiskekraft|hvetetortilla|fullkornstortilla|grovlefse|tynnlefse|potetkaker|grove|frokost|grovt|rugsprø|husmann|sportsknekkebrød|leksands|barn|havrefras|cheerios|weetabix|kornmo|puffa|crusli|havregrøt|lettkokt|hveteklid|hvetekim|chiapudding|proteinpudding|proteinmelk|gresk|urter|litago|sjokomelk|kakaomelk|mellombar|müslibar|havrebar|nøttebar|fruktbar|lakrisbåter|bringebærlakris|skumbananer|sjokoladerosiner|salte|cashew|pistasjnøtter|nøtteblanding|studentermat|tørket|aprikoser|pecannøtter|hasselnøtter|paranøtter|macadamia|kokosflak|sukkerfri|proteinsjokolade|bløtkakebunn|kakebunn|terteskjell|pizzadeig|butterdeig|vårrulledeig|kyllingsuppe|misosuppe|ramyun|indomie|kimchi|gochujang|sambal|harissa|tandoori|masala|karripasta|grønn karri|kokosfløte|ananasbiter|hermetisk|pærer|fruktcocktail|flådde tomater|passata|tomatsaus|pastasaus|alfredosaus|carbonara|bolognese|lasagnesaus|tacokrydder|fajita|burrito|enchilada|nachos|ostesaus|salsasaus|økologisk|glutenfri brød|laktosefri yoghurt|sukkerfri saft|light|zero|max|original|classic|familiepakning|storpakning|porsjon|fersk|frossen|kjølt|røkt|grillet|stekt|kokt|marinert|krydret|ferdig|halvfabrikat|middagstips|tilbehør|snacks|dessert|frokostbrød|matpakke|lunsj
helmelk|activia|danone|cottage|q kefir|skyr drikke|yt|tine yoghurt|e+|snøfrisk|ridder|ostehøvel|skivet ost|nøkkelost|gräddost|port salut|edamer|gouda|raclette|grillost|ostepølse|smørbar|vita|soft flora|olivero|smørblanding|ghee|kokosolje|kneippbrød|fiskebrød|fransk landbrød|rugsikt|bondebrød|grovbrød skivet|gulrotbrød|mørkt brød|lyst brød|grove rundstykker|frokostrundstykker|halvstekte|fryste rundstykker|steinovnsbakt|loff skivet|kornbrød|eltefritt|glutenfritt brød|havrerundstykker|brødskiver|kaviar mild|mills kaviar|kalvesylte|lammerull|ribberull|kjøttpålegg|skinkepålegg|salami skivet|kyllingfilet pålegg|røkt kalkun|smørepålegg|ostepålegg|sjokopålegg|banan pålegg|syltetøy jordbær|bringebærsyltetøy|appelsinmarmelade|eplemos|honning flytende|nortura|prior kylling|norsk kylling|kyllingkjøttdeig|kyllingpølser|kyllinginnerfilet|kyllingschnitzel|svineschnitzel|pølser|kjøttdeig 5%|kjøttdeig storfe|kjøttdeig svin|lammekjøttdeig|biffstrimler|oksestek|flatbiff|mørbrad|entrecôte|ribeye|t-bone|svinekoteletter|ribbesteik|bacon terninger|baconskiver|røkt laks|laks porsjon|torskeloins|fiskekaker hjemmelagde|fiskepinner findus|fiskegrateng fryst|reker kokte|reker pillede|kongereker|tunfisk i olje|tunfisk i vann|makrell filet|kippers|sild i tomat|fiskeboller lerum|eple pink lady|granny smith|royal gala|pære conference|bananer øko|druer grønne|druer røde|appelsin navel|klementiner spania|kiwi gul|avocado klar|sitron øko|tomat bunt|salat mix|ruccola mix|agurk mini|paprika rød|paprika gul|potet almen|kokepoteter|bakepoteter|nypoteter|gulrot pose|løk gul|brokkolini|nudler kylling|mr lee|ramen nudler|ris jasmin|ris basmati|parboiled|fullkornsris|havregryn store|lettkokte|kornflakes|special k|coco pops|frosties|cruesli|musli|granola bar|pepsi max|cola zero|fanta zero|solo super|farris lime|vann boks|juice appelsin|tropicana|god morgen juice|eplenektar|saft solbær|saft jordbær|kaffe filtermalt|ali kaffe|joh johannson|nescafé gull|kaffekapsel|te pose|husholdningspapir|toalettpapir lambi|tørkeruller|oppvaskmiddel|maskinoppvask|vaskemiddel color|tøymykner|klesvask|blekemiddel|toalettblokk|wc rens|såpe flytende|håndsåpe refill|søppelposer|bioposer|plastbokser|smørbrødkjeks|kremkjeks|lefser|potetlomper|tortilla wraps|tacosaus mild|salsa medium|guacamole mix|rømme taco|grøt barn|ella's kitchen|klemmepose frukt|bleier str|libero bleier|pampers bleier|våtservietter baby|juleøl|juleskum|julemarsipan|nisseøl|julebrød|risengrynsgrøt|multekrem|serinakaker|sirupsnipper|smultringer|lefse jul|kålrabistappe|ertestuing|surkål jul|rødkål jul|tyttebærsyltetøy|julemat
kremost naturell|kremost urter|smøreost reker|smøreost skinke|baconost tube|reker tube|kaviar tube|majones tube|sennep tube|lettmelk 1 liter|helmelk 1 liter|ekstra lett melk|laktosefri lettmelk|kefir naturell|biola blåbær|yoghurt jordbær|yoghurt vanilje|yoghurt naturell|skyr blåbær|skyr jordbær|go morgen yoghurt|kesam vanilje|kesam naturell|lett kesam|rømme lett|crème fraîche lett|kremfløte 37|matfløte 10|seterrømme 35|gulost 1 kg|norvegia skivet|jarlsberg skivet|brunost skivet|gudbrandsdalsost|fløtemysost|mysost|ekte geitost|snøfrisk naturell|kremgo|grovbrød skåret|helkornbrød|kneipp|fiberrik|rugbrød skåret|loff skåret|bagetter|rundstykker grove|kornmo brød|bakers|mesterbakeren brød|kjøttdeig 14|kjøttdeig 6|karbonadedeig 5|kyllingfilet 1 kg|kyllingfilet naturell|kyllinglårfilet naturell|kyllingvinger krydret|fiskekaker 450|fiskeboller i kraft|torskefilet naturell|laksefilet naturell|seifilet naturell|fiskegrateng 1 kg|grandiosa original|pizza margherita|pizza pepperoni|frossenpizza|lasagne fryst|tortilla original|tortilla fullkorn|tacokrydder original|havregryn lettkokte|müsli naturell|frokostblanding barn|cornflakes original|havrefras original|spaghetti 1 kg|penne 500 g|fusilli 500 g|ris 1 kg|basmatiris 1 kg|jasminris 1 kg|nudler biff|kaffe filtermalt 500|kaffe kokmalt|kaffe hele bønner|te sort|kakao pulver|appelsinjuice 1 liter|eplejuice 1 liter|saft bringebær|saft appelsin|cola 1,5|cola zero 1,5|pepsi max 1,5|farris naturell|toalettpapir 8|toalettpapir 24|tørkepapir 4|vaskemiddel flytende|universalrengjøring|tannkrem barn|tannbørste myk|deodorant roll on|bleier 4|bleier 5|egg 12|egg 18|egg 6|frittgående egg 12|smør 250|smør 500|melange margarin|mandarin|avokado moden|cherrytomat
kremfløte laktosefri|matfløte laktosefri|rømme laktosefri|quark|pecorino|grana padano|emmentaler|taleggio|roquefort|ost i skiver laktosefri|hytteost|melkefri ost|vegansk ost|plantebasert yoghurt|havredrikk barista|kaffemelk|iskaffe boks|kald kaffe|shake|kefir jordbær|kulturmelk lett|kjernemelk|surmelk|tjukkmelk|perlebygg|risgryn|arborio|villris|rød ris|nudler egg|udon|soba|glassnudler|spaghetti fullkorn|pasta glutenfri|linsepasta|kikertpasta|lasagne fersk|tortellini ost|ravioli spinat|gnocchi potet|polentamel|durummel|sammalt hvete|rug sammalt|bokhvete|peanøtter salte|tørkede tranebær|goji|dadler uten stein|rosiner pose|kokosvann|mandelsmør|sirup lys|honning kremet|melis pose|perlesukker|farin|kokossukker|kakaonibs|bakesjokolade|sjokoladeknapper|strøssel|husblas|kremfix|tørrgjær|fersk gjær|surdeig|hjortetakksalt|brødmiks|vaffelmiks|pannekakemiks|muffinsmiks|vaffelrøre|lapper|skillingsboller|kanelsnurr|berlinerboller|rosinboller|bolle|pain au chocolat|rugbrød dansk|toastbrød|polarbrød original|kneippbrød grovt|sirupsbrød|julekake glutenfri|kjeks havre|grahamskjeks|kremfylte|sjokoladefylte|kjeksmix|sandkakedeig|kransekakemiks|brownies|kakestykker|sjokoladekake fryst|kvæfjordkake|suksessterte|eplepai|kringle|wienerstang|croissant fryst|baguette fryst|hvitløksbaguette|pizzaboller|pizzasnurrer|pirog|samosa|nuggets|kyllingvinger fryst|chicken wings|kyllingfilet fryst|kyllingstrimler|kyllingkebab fryst|hamburgere fryst|kjøttkaker fryst|fiskekaker fryst|fiskeburger fryst|laks fryst|torsk fryst|sei fryst|reker fryst|scampi fryst|blåskjell fryst|blandede grønnsaker|grønnsaksblanding|brokkoli fryst|blomkål fryst|spinat fryst|erter fryst|mais fryst|bønner fryst|rosenkål fryst|potetkroketter|mozzarellasticks|is pinne|is beger|frozen yoghurt|kjeks is|softis|sandwich is|lollipop|isvafler|fruktsalat|frukt tørket|eplechips|mikropopcorn|linsechips|grønnsakschips|kringler salte|peanøttflips|ostepuffs|bugles|doritos|lays|estrella|maarud potetgull|sørlandschips havsalt|kims sour cream|popchips|snackskrydder|dipp|ostedipp|rømmedipp|taco skjell|tortillabrød|mini tortilla|taco kit|fajita kit|burrito kit|wraps fullkorn|pita fullkorn|naan hvitløk|papadum|thai|kinesisk|japansk|meksikansk|italiensk pasta|tyrkisk|libanesisk|hummus naturell|baba ganoush|viltsaus|pepper saus|sopp saus|ostesaus mix|sausmiks|jus|pepper sort|pepper hvit|røkt paprika|koriander malt|krydderblanding|urtesalt|flaksalt|sitronsalt|chiliflak|cayenne|ingefær malt|kanel malt|kardemomme malt|vaniljesukker pose|eggedosis|kremfløte 0,5|vanlje saus|sjokolade saus|riskrem fersk|dessertyoghurt|puddingpulver|fruktsuppe|sviskegrøt|rabarbragrøt|rødgrøt|crème brûlée|karamellpudding fersk|kokosboller|kokostopper|krembananer|sjokoladebit|hvit sjokolade|sjokolade 70|sjokolade nøtter|nøttesjokolade|fruktnøtt|sjokoladeegg|påskeegg|adventskalender|godteripose|lakrisstang|sure|drops|kjærlighet på pinne|popcorn søt|fudge|nougat|marsipanbrød|glutenfri kjeks|laktosefri is|vegansk is|plantebasert pålegg|tempeh|seitan|soyabønner|edamame fryst|linser røde|linser grønne|bønner kidney|svarte bønner|hvite bønner|bønner i tomatsaus|baked beans|kikerter hermetisk|mais hermetisk|erter hermetisk|champignon hermetisk|ananas hermetisk|fersken hermetisk|tomater hermetisk|jalapeños|rødbeter syltet|agurk syltet|løk syltet|paprika grillet|oliven grønne|oliven sorte|tunfisk boks|makrell boks|sardiner boks|ansjos boks|krabbe boks|laks boks|leverpostei boks|kjøttboller boks|lapskaus boks|suppe boks|suppe pose|snarsuppe|kopp-suppe|nudler kopp|ferdigmiddag|ferdigretter fryst|middag for to|matkasse|salatbar|ferdigsalat|pastasalat|kyllingsalat|waldorfsalat|sushi ferdig|sandwich|baguette fylt|wrap ferdig|smoothie ferdig|fruktjuice|tomatjuice|appelsinjuice fersk|juice multivitamin|juice eple|juice ananas|juice grapefrukt|juice tranebær|iste fersken|lemonade|limonade|ginger beer|sodavann|kullsyre|smaksatt vann|kildevann|vann 1,5|vann 0,5|brus 0,5|brus 1,5|brus boks|energidrikk sukkerfri|sportsdrikk|espressobønner|kaffe instant|kaffekapsler nespresso|te grønn|te frukt|te urte|te is|kakao instant|varm sjokolade|melk kakao|juicebokser|fruktdrikk|nektar appelsin|solbærtoddy|saft flaske|konsentrat|sirup kaffe|alkoholfri gin|øl boks|øl flaske|ipa øl|pils|bayer|bokkøl|juleøl boks|hvete øl|stout|lettøl boks|alkoholfritt øl boks|rensemiddel|allrengjøring|baderomsrens|kjøkkenrens|glassrens|ovnsrens|grillrens|fettløser|kalkløser|rustfjerner|skurekrem|skuresvamp|oppvaskklut|engangshansker|vaskeklut|mikrofiber|søppelsekk|papirkopper|sugerør|kaffefilter 4|servietter papir|stearinlys hvite|lighter gass|batteri aa|batteri aaa|led pære|skjøteledning|dusjgele|såpestykke|allergi|halstabletter|sinkpastill|vitaminer|omega-3|c-vitamin|kalsium|babymat glass|babygrøt|kjeks barn|katteleker|hundebein|hundesnacks|fiskefôr|kaninfôr|grønnsaker økologisk|frukt økologisk|egg økologisk|melk økologisk|kjøtt økologisk|tine lettmelk|q lettmelk|tine helmelk|tine ekstra lett|q melk|røros melk|rørosmeieriet melk|synnøve jarlsberg|tine norvegia|tine brunost|tine smør|bremykt original|soft flora original|vita hjertego original|melange flytende|extra virgin|rapsolje kaldpresset|stekeolje|stekesmør|smør usaltet|smør saltet|lurpak|kerrygold|president smør|tine kremost|philadelphia original|castello blå|castello brie|kvibille|arla ost|apetina feta|halloumi grill'''.replace('\n', ' | ').split(' | ')
TERMS = list(dict.fromkeys(w.strip() for t in TERMS for w in (t.split('|') if '|' in t else t.split()) if w.strip()))

STOP = {'unik', 'inntil', 'metervare', 'under', 'klar', 'lisa', 'loop', 'dig', 'dream', 'noel', 'zeta', 'tsl', 'onna',
        'smartstore', 'magic store', 'bladcentralen', 'freshflowers', 'partydeco', 'international collection', 'paramount'}


def brand_terms(min_n=3):
    """Ekstra søkeord: merkenavn fra alle.json og Oda-varene som ikke er søkt på før (finner varer søkeordene over bommer på)."""
    import collections
    c = collections.Counter()
    try:
        d = json.load(open('alle.json', encoding='utf-8'))
        for r in d['p']:
            if r[2]:
                c[r[2]] += 1
    except Exception:
        pass
    try:
        for v in X.load().get('oda', {}).values():
            if v.get('b'):
                c[v['b']] += 1
    except Exception:
        pass
    out = []
    for b, n in c.most_common():
        b = re.sub(r'[®™]', '', b.lower())
        b = re.sub(r'\(.*?\)|\b(as|asa|sa|ab|a/s|gmbh|ltd|mh|lagerført|dagligvare)\b', ' ', b)
        b = re.sub(r'\s+', ' ', b).strip(' -.,')
        if n >= min_n and len(b) > 2 and b not in STOP and not b.isdigit():
            out.append(b)
    return out


def cat_terms():
    """Ekstra søkeord: kategorinavn fra NorgesGruppen- og Oda-varene (f.eks. «smøreoster», «påleggsalat»).
    Brede søk stopper etter 1000 treff; smalere kategorisøk finner varer de brede søkene ikke når."""
    out = []
    try:
        ex = X.load()
        for v in list(ex.get('ng', {}).values()) + list(ex.get('oda', {}).values()):
            for part in re.split(r' / ', v.get('c') or ''):
                part = re.sub(r'\s+', ' ', part.lower()).strip(' -.,')
                if 2 < len(part) <= 40 and part not in STOP:
                    out.append(part)
    except Exception:
        pass
    return list(dict.fromkeys(out))


_last = [0.0]


def get(url):
    for n in range(3):
        w = 1.05 - (time.time() - _last[0])
        if w > 0:
            time.sleep(w)
        _last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'}), timeout=30)
            return json.loads(r.read())
        except urllib.error.HTTPError as ex:
            if ex.code in (429, 500, 502, 503, 504):
                time.sleep(5 * 2 ** n)
                continue
            return None
        except Exception:
            time.sleep(3 * 2 ** n)
    return None


def products(obj):
    out = []
    if isinstance(obj, dict):
        if obj.get('contentType') == 'product' and isinstance(obj.get('contentData'), dict):
            out.append(obj)
        else:
            for v in obj.values():
                out += products(v)
    elif isinstance(obj, list):
        for v in obj:
            out += products(v)
    return out


def total(obj):
    if isinstance(obj, dict):
        t = obj.get('total')
        if isinstance(t, int):
            return t
        if isinstance(t, dict) and isinstance(t.get('value'), int):
            return t['value']
        h = obj.get('hits')
        if isinstance(h, dict):
            return total(h)
    return None


SIZE = re.compile(r'(\d+(?:[.,]\d+)?(?:\s*x\s*\d+(?:[.,]\d+)?)?)\s*(kg|g|ml|cl|dl|l|stk|pk|rl|m)\b', re.I)


def norm(hit, chain):
    d = hit['contentData']
    e = str(hit.get('contentId') or d.get('ean') or '').strip()
    if not e.isdigit() or len(e) < 8:
        return None
    if d.get('isRevoked') or d.get('isForSale') is False:
        return None
    kg = bool(d.get('productSoldByWeight') and not d.get('productByWeightSoldAsItem'))
    if kg and 'kg' not in (str(d.get('unit') or '').lower(), str(d.get('calcUnit') or '').lower()):
        return None  # vektvare uten tydelig kilopris
    p = d.get('pricePerUnitOriginal') or d.get('pricePerUnit')
    try:
        p = round(float(p), 2)
    except Exception:
        return None
    if p <= 0 or (kg and not 5 <= p <= 2000):
        return None
    title = (hit.get('title') or d.get('title') or '').strip()
    sub = (hit.get('description') or d.get('subtitle') or '').strip()
    if not title:
        return None
    k = ''
    m = SIZE.search(sub)
    if m:
        k = m.group(1).replace(',', '.').replace(' ', '') + ' ' + m.group(2).lower()
    cat = ' / '.join(x for x in [d.get('categoryName'), d.get('shoppingListGroupName'), d.get('shoppingListGroupName1')] if x)
    cat = ' / '.join(dict.fromkeys(cat.split(' / ')))
    img = (d.get('imagePath') or f'{e}/{chain}').strip('/')
    v = {'n': (title + ' ' + sub).strip(), 'b': (d.get('brand') or '').strip(), 'k': k,
         'i': f'bilder.ngdata.no/{img}/large.jpg', 'c': cat, 'p': p}
    if kg:  # vektvare (løsvekt frukt og grønt, ost, kjøtt): prisen er kilopris og vises slik
        v.update({'n': re.sub(r'\s*\(pris per kg\)$', '', v['n']) + ' (pris per kg)', 'k': '1 kg', 'kg': 1})
    return e, v


def kjenn_igjen(cid, stats):
    """Finn ut hvilken butikk en kjede-id er, ved å sammenligne prisene med kjente butikkpriser i alle.json.
    Godtas bare med minst 40 felles varer, minst 70 % like priser og klar avstand til nest beste butikk."""
    d = json.load(open('alle.json', encoding='utf-8'))
    known = {r[0]: {d['s'][x[0]]: x[1] for x in r[6] if x[2] <= 14} for r in d['p']}
    hit, n = {}, {}
    seen, req = set(), 0
    for t in ('melk', 'ost', 'kaffe', 'pasta', 'sjokolade', 'brød', 'saus', 'juice', 'såpe', 'pizza'):
        res = get(API.format(cid=cid) + '?' + urllib.parse.urlencode({'search': t, 'page_size': PAGE}))
        req += 1
        for h in products(res) if res else []:
            r = norm(h, 'kmh')
            if not r or r[0] in seen:
                continue
            seen.add(r[0])
            for s, p in known.get(r[0], {}).items():
                if s in ('meny', 'spar', 'joker'):
                    n[s] = n.get(s, 0) + 1
                    hit[s] = hit.get(s, 0) + (abs(p - r[1]['p']) < 0.011)
    sc = sorted(((hit[s] / n[s], s) for s in n if n[s] >= 40), reverse=True)
    stats.setdefault('ng_kjenn', {})[cid] = {s: f'{hit[s]}/{n[s]}' for s in n}
    if sc and sc[0][0] >= 0.7 and (len(sc) < 2 or sc[0][0] - sc[1][0] >= 0.15):
        return sc[0][1], req
    return None, req


def run(stats=None):
    stats = stats if stats is not None else {}
    T0 = time.time()
    ex = X.load()
    ng = ex.setdefault('ng', {})
    today = datetime.date.today().isoformat()
    before = len(ng)
    req = 0
    chains = {}
    for cid in CHAINS:
        res = get(API.format(cid=cid) + '?' + urllib.parse.urlencode({'search': 'melk', 'page_size': 5}))
        req += 1
        ps = products(res) if res else []
        if ps:
            nm = (ps[0]['contentData'].get('imagePath') or '').split('/')[-1].lower()
            if nm in WANT and nm not in chains.values():
                chains[cid] = nm
            elif nm not in WANT:
                nm, r2 = kjenn_igjen(cid, stats)
                req += r2
                if nm and nm not in chains.values():
                    chains[cid] = nm
    stats['ng_kjeder'] = chains
    # rekkefølge: nye søkeord først, deretter de som er lengst siden sist
    state = ex.setdefault('ng_state', {})
    when = state.setdefault('t', {})
    allterms = list(dict.fromkeys(TERMS + brand_terms() + cat_terms()))
    stats['ng_søkeord_totalt'] = len(allterms)
    terms = sorted(allterms, key=lambda t: when.get(t, ''))
    seen = set()
    done_terms = 0
    for t in terms:
        if req >= MAX_REQ or time.time() - T0 > TIME_LIMIT:
            break
        for cid, chain in chains.items():
            page, first, res = 1, None, None
            while req < MAX_REQ and time.time() - T0 < TIME_LIMIT:
                res = get(API.format(cid=cid) + '?' + urllib.parse.urlencode({'search': t, 'page_size': PAGE, 'page': page}))
                req += 1
                ps = products(res) if res else []
                if ps and page > 1 and ps[0].get('contentId') == first:
                    break  # søket støtter ikke sideveksling
                if ps and page == 1:
                    first = ps[0].get('contentId')
                for h in ps:
                    r = norm(h, chain)
                    if not r:
                        continue
                    e, v = r
                    cur = ng.get(e) or {'p': {}}
                    prices = cur.get('p', {})
                    prices[chain] = v.pop('p')
                    v['p'] = prices
                    v['d'] = today
                    if cur.get('i') and chain != 'meny':
                        v['i'] = cur['i']
                    ng[e] = v
                    seen.add(e)
                tot = total(res)
                if len(ps) < PAGE or page >= 10 or (tot is not None and page * PAGE >= tot):
                    break
                page += 1
        if res is not None:
            when[t] = today
        done_terms += 1
    stats.update({'ng_forespørsler': req, 'ng_søkeord': done_terms, 'ng_sett': len(seen),
                  'ng_nye': len(ng) - before, 'ng_totalt': len(ng)})
    X.save(ex)
    return stats


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False))
