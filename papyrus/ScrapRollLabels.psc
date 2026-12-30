Scriptname ScrapRollLabels Hidden

; Fallback for unlabeled pickups only. Use the source FormID for the first
; argument. Leave native names alone and pass an English category for other
; objects. A missing category is treated as scenery.
; IDs -1 through -24 identify original district art, including the whole city.
; Never look up these IDs as forms.
String Function Resolve(Int baseId, String generic) Global
    If baseId < 0 && baseId >= -24
        If baseId == -1
            generic = "Row houses"
        ElseIf baseId == -2
            generic = "City block"
        ElseIf baseId == -3
            generic = "Rail yard"
        ElseIf baseId == -4
            generic = "Ballpark"
        ElseIf baseId == -5
            generic = "Harbor pier"
        ElseIf baseId == -6
            generic = "Old town"
        ElseIf baseId == -7
            generic = "Waterfront"
        ElseIf baseId == -8
            generic = "Downtown"
        ElseIf baseId == -9
            generic = "Peninsula"
        ElseIf baseId == -10
            generic = "Borough"
        ElseIf baseId == -11
            generic = "City center"
        ElseIf baseId == -12
            generic = "Skyline"
        ElseIf baseId == -13
            generic = "Boston"
        ElseIf baseId == -14
            generic = "Brick mill"
        ElseIf baseId == -15
            generic = "State House dome"
        ElseIf baseId == -16
            generic = "Clock tower"
        ElseIf baseId == -17
            generic = "Glass spire"
        ElseIf baseId == -18
            generic = "Arch bridge"
        ElseIf baseId == -19
            generic = "Harbor islands"
        ElseIf baseId == -20
            generic = "Charles River bend"
        ElseIf baseId == -21
            generic = "Quarry ridge"
        ElseIf baseId == -22
            generic = "Coastal cape"
        ElseIf baseId == -23
            generic = "Blue Hills"
        ElseIf baseId == -24
            generic = "River delta"
        EndIf
    ElseIf baseId == 0x03A63F || baseId == 0x03A640 || baseId == 0x03A641 || baseId == 0x063874 || baseId == 0x0E3AAB || baseId == 0x0E3AAC
        generic = "Tire"
    ElseIf baseId == 0x189160 || baseId == 0x1A594B || baseId == 0x1A594C
        generic = "Trash can"
    ElseIf baseId == 0x18B21C || baseId == 0x18B21D || baseId == 0x18B21E || baseId == 0x1AE1F9
        generic = "Crate"
    ElseIf baseId == 0x1A77E9 || baseId == 0x1A77EE || baseId == 0x1A77F1 || baseId == 0x1A77F3 || baseId == 0x1A780B || baseId == 0x1A781C || baseId == 0x1A784B || baseId == 0x1AAE03 || baseId == 0x1AAE04 || baseId == 0x1AAE05 || baseId == 0x1AAE06
        generic = "File box"
    ElseIf baseId == 0x018CD4
        generic = "Barrel"
    ElseIf baseId == 0x183D03
        generic = "Drive-in speaker"
    ElseIf baseId == 0x04A071
        generic = "Tree"
    ElseIf baseId == 0x1236B6
        generic = "Dead tree"
    ElseIf baseId == 0x086215
        generic = "Street lamp"
    ElseIf baseId == 0x054CB0
        generic = "Car"
    ElseIf baseId == 0x0BAFB0
        generic = "Rubble"
    ElseIf generic == "Snag"
        generic = "Dead tree"
    ElseIf generic == "Lamp"
        generic = "Street lamp"
    ElseIf generic == ""
        generic = "Scenery"
    EndIf

    ; These two common MISC records reflect installed translations even when
    ; the game reports English. Neither call reads the player's inventory.
    String pencil = ""
    String caps = ""
    Form probe = Game.GetForm(0x059AF8)
    If probe
        pencil = probe.GetName()
    EndIf
    If pencil != "연필"
        probe = Game.GetForm(0x00000F)
        If probe
            caps = probe.GetName()
        EndIf
    EndIf

    If pencil == "연필" || caps == "병뚜껑" || caps == "병 뚜껑" || caps == "캡" || caps == "보틀캡" || caps == "보틀 캡" || caps == "병뚜껑 (캡)" || caps == "병뚜껑(캡)"
        If generic == "Tree"
            Return "나무"
        ElseIf generic == "Dead tree"
            Return "고사목"
        ElseIf generic == "Street lamp"
            Return "가로등"
        ElseIf generic == "Desk lamp"
            Return "탁상등"
        ElseIf generic == "Light fixture"
            Return "조명 기구"
        ElseIf generic == "Oil lamp"
            Return "석유 램프"
        ElseIf generic == "Cardboard box"
            Return "골판지 상자"
        ElseIf generic == "Cart"
            Return "손수레"
        ElseIf generic == "Tire"
            Return "타이어"
        ElseIf generic == "Trash can"
            Return "쓰레기통"
        ElseIf generic == "Crate"
            Return "나무 상자"
        ElseIf generic == "File box"
            Return "서류 상자"
        ElseIf generic == "Car"
            Return "자동차"
        ElseIf generic == "Rubble"
            Return "잔해"
        ElseIf generic == "Vehicle"
            Return "차량"
        ElseIf generic == "Furniture"
            Return "가구"
        ElseIf generic == "Container"
            Return "보관함"
        ElseIf generic == "Structure"
            Return "구조물"
        ElseIf generic == "Scenery"
            Return "배경 소품"
        ElseIf generic == "Supply"
            Return "보급품"
        ElseIf generic == "Gear"
            Return "장비"
        ElseIf generic == "House"
            Return "주택"
        ElseIf generic == "Drive-in speaker"
            Return "자동차 극장 스피커"
        ElseIf generic == "Barrel"
            Return "드럼통"
        ElseIf baseId == -1
            Return "연립주택"
        ElseIf baseId == -2
            Return "시가지 한 블록"
        ElseIf baseId == -3
            Return "철도 조차장"
        ElseIf baseId == -4
            Return "야구장"
        ElseIf baseId == -5
            Return "항구 부두"
        ElseIf baseId == -6
            Return "구시가지"
        ElseIf baseId == -7
            Return "해안 지구"
        ElseIf baseId == -8
            Return "번화가"
        ElseIf baseId == -9
            Return "반도"
        ElseIf baseId == -10
            Return "자치구"
        ElseIf baseId == -11
            Return "도심"
        ElseIf baseId == -12
            Return "도시 스카이라인"
        ElseIf baseId == -13
            Return "보스턴"
        ElseIf baseId == -14
            Return "벽돌 공장"
        ElseIf baseId == -15
            Return "주의사당 돔"
        ElseIf baseId == -16
            Return "시계탑"
        ElseIf baseId == -17
            Return "유리 첨탑"
        ElseIf baseId == -18
            Return "아치교"
        ElseIf baseId == -19
            Return "항구의 섬들"
        ElseIf baseId == -20
            Return "찰스강 굽이"
        ElseIf baseId == -21
            Return "채석장 능선"
        ElseIf baseId == -22
            Return "해안 곶"
        ElseIf baseId == -23
            Return "블루 힐스"
        ElseIf baseId == -24
            Return "삼각주"
        EndIf
    ElseIf pencil == "Pencil" && (caps == "Bottlecap" || caps == "Bottle Cap" || caps == "Caps")
        Return generic

    ElseIf pencil == "Bleistift" || caps == "Kronkorken"
        If generic == "Tree"
            Return "Baum"
        ElseIf generic == "Dead tree"
            Return "Toter Baum"
        ElseIf generic == "Street lamp"
            Return "Straßenlaterne"
        ElseIf generic == "Desk lamp"
            Return "Schreibtischlampe"
        ElseIf generic == "Light fixture"
            Return "Leuchte"
        ElseIf generic == "Oil lamp"
            Return "Öllampe"
        ElseIf generic == "Cardboard box"
            Return "Pappkarton"
        ElseIf generic == "Cart"
            Return "Handwagen"
        ElseIf generic == "Tire"
            Return "Reifen"
        ElseIf generic == "Trash can"
            Return "Mülleimer"
        ElseIf generic == "Crate"
            Return "Holzkiste"
        ElseIf generic == "File box"
            Return "Aktenbox"
        ElseIf generic == "Car"
            Return "Auto"
        ElseIf generic == "Rubble"
            Return "Trümmer"
        ElseIf generic == "Vehicle"
            Return "Fahrzeug"
        ElseIf generic == "Furniture"
            Return "Möbel"
        ElseIf generic == "Container"
            Return "Behälter"
        ElseIf generic == "Structure"
            Return "Bauwerk"
        ElseIf generic == "Scenery"
            Return "Kulisse"
        ElseIf generic == "Supply"
            Return "Vorrat"
        ElseIf generic == "Gear"
            Return "Ausrüstung"
        ElseIf generic == "House"
            Return "Haus"
        ElseIf generic == "Drive-in speaker"
            Return "Autokino-Lautsprecher"
        ElseIf generic == "Barrel"
            Return "Fass"
        ElseIf baseId == -1
            Return "Reihenhäuser"
        ElseIf baseId == -2
            Return "Häuserblock"
        ElseIf baseId == -3
            Return "Rangierbahnhof"
        ElseIf baseId == -4
            Return "Baseballstadion"
        ElseIf baseId == -5
            Return "Hafenpier"
        ElseIf baseId == -6
            Return "Altstadt"
        ElseIf baseId == -7
            Return "Uferpromenade"
        ElseIf baseId == -8
            Return "Innenstadt"
        ElseIf baseId == -9
            Return "Halbinsel"
        ElseIf baseId == -10
            Return "Stadtbezirk"
        ElseIf baseId == -11
            Return "Stadtzentrum"
        ElseIf baseId == -12
            Return "Stadtsilhouette"
        ElseIf baseId == -13
            Return "Boston"
        ElseIf baseId == -14
            Return "Backsteinfabrik"
        ElseIf baseId == -15
            Return "Kuppel des Kapitols"
        ElseIf baseId == -16
            Return "Uhrturm"
        ElseIf baseId == -17
            Return "Glaswolkenkratzer"
        ElseIf baseId == -18
            Return "Bogenbrücke"
        ElseIf baseId == -19
            Return "Hafeninseln"
        ElseIf baseId == -20
            Return "Schleife des Charles River"
        ElseIf baseId == -21
            Return "Steinbruchkamm"
        ElseIf baseId == -22
            Return "Kap"
        ElseIf baseId == -23
            Return "Blue Hills"
        ElseIf baseId == -24
            Return "Flussdelta"
        EndIf

    ElseIf pencil == "Crayon" || pencil == "Crayon à papier" || pencil == "Crayon de bois" || caps == "Capsule" || caps == "Capsules"
        If generic == "Tree"
            Return "Arbre"
        ElseIf generic == "Dead tree"
            Return "Arbre mort"
        ElseIf generic == "Street lamp"
            Return "Lampadaire"
        ElseIf generic == "Desk lamp"
            Return "Lampe de bureau"
        ElseIf generic == "Light fixture"
            Return "Luminaire"
        ElseIf generic == "Oil lamp"
            Return "Lampe à huile"
        ElseIf generic == "Cardboard box"
            Return "Boîte en carton"
        ElseIf generic == "Cart"
            Return "Chariot"
        ElseIf generic == "Tire"
            Return "Pneu"
        ElseIf generic == "Trash can"
            Return "Poubelle"
        ElseIf generic == "Crate"
            Return "Caisse"
        ElseIf generic == "File box"
            Return "Boîte d'archives"
        ElseIf generic == "Car"
            Return "Voiture"
        ElseIf generic == "Rubble"
            Return "Gravats"
        ElseIf generic == "Vehicle"
            Return "Véhicule"
        ElseIf generic == "Furniture"
            Return "Meuble"
        ElseIf generic == "Container"
            Return "Conteneur"
        ElseIf generic == "Structure"
            Return "Structure"
        ElseIf generic == "Scenery"
            Return "Décor"
        ElseIf generic == "Supply"
            Return "Provision"
        ElseIf generic == "Gear"
            Return "Équipement"
        ElseIf generic == "House"
            Return "Maison"
        ElseIf generic == "Drive-in speaker"
            Return "Haut-parleur du ciné-parc"
        ElseIf generic == "Barrel"
            Return "Fût"
        ElseIf baseId == -1
            Return "Maisons mitoyennes"
        ElseIf baseId == -2
            Return "Îlot urbain"
        ElseIf baseId == -3
            Return "Gare de triage"
        ElseIf baseId == -4
            Return "Stade de baseball"
        ElseIf baseId == -5
            Return "Quai du port"
        ElseIf baseId == -6
            Return "Vieille ville"
        ElseIf baseId == -7
            Return "Front de mer"
        ElseIf baseId == -8
            Return "Quartier commerçant"
        ElseIf baseId == -9
            Return "Péninsule"
        ElseIf baseId == -10
            Return "Arrondissement"
        ElseIf baseId == -11
            Return "Centre-ville"
        ElseIf baseId == -12
            Return "Silhouette urbaine"
        ElseIf baseId == -13
            Return "Boston"
        ElseIf baseId == -14
            Return "Usine en briques"
        ElseIf baseId == -15
            Return "Dôme du Capitole"
        ElseIf baseId == -16
            Return "Tour de l’horloge"
        ElseIf baseId == -17
            Return "Flèche de verre"
        ElseIf baseId == -18
            Return "Pont en arc"
        ElseIf baseId == -19
            Return "Îles du port"
        ElseIf baseId == -20
            Return "Méandre de la Charles"
        ElseIf baseId == -21
            Return "Crête de la carrière"
        ElseIf baseId == -22
            Return "Cap rocheux"
        ElseIf baseId == -23
            Return "Blue Hills"
        ElseIf baseId == -24
            Return "Delta"
        EndIf

    ElseIf pencil == "Lápiz" || pencil == "Lapiz" || caps == "Chapa" || caps == "Chapas"
        If generic == "Tree"
            Return "Árbol"
        ElseIf generic == "Dead tree"
            Return "Árbol seco"
        ElseIf generic == "Street lamp"
            Return "Farola"
        ElseIf generic == "Desk lamp"
            Return "Lámpara de escritorio"
        ElseIf generic == "Light fixture"
            Return "Luminaria"
        ElseIf generic == "Oil lamp"
            Return "Lámpara de aceite"
        ElseIf generic == "Cardboard box"
            Return "Caja de cartón"
        ElseIf generic == "Cart"
            Return "Carrito"
        ElseIf generic == "Tire"
            Return "Neumático"
        ElseIf generic == "Trash can"
            Return "Cubo de basura"
        ElseIf generic == "Crate"
            Return "Cajón"
        ElseIf generic == "File box"
            Return "Archivador"
        ElseIf generic == "Car"
            Return "Coche"
        ElseIf generic == "Rubble"
            Return "Escombros"
        ElseIf generic == "Vehicle"
            Return "Vehículo"
        ElseIf generic == "Furniture"
            Return "Mueble"
        ElseIf generic == "Container"
            Return "Contenedor"
        ElseIf generic == "Structure"
            Return "Estructura"
        ElseIf generic == "Scenery"
            Return "Decorado"
        ElseIf generic == "Supply"
            Return "Suministro"
        ElseIf generic == "Gear"
            Return "Equipo"
        ElseIf generic == "House"
            Return "Casa"
        ElseIf generic == "Drive-in speaker"
            Return "Altavoz del autocine"
        ElseIf generic == "Barrel"
            Return "Barril"
        ElseIf baseId == -1
            Return "Casas adosadas"
        ElseIf baseId == -2
            Return "Manzana"
        ElseIf baseId == -3
            Return "Patio ferroviario"
        ElseIf baseId == -4
            Return "Estadio de béisbol"
        ElseIf baseId == -5
            Return "Muelle del puerto"
        ElseIf baseId == -6
            Return "Casco antiguo"
        ElseIf baseId == -7
            Return "Frente marítimo"
        ElseIf baseId == -8
            Return "Zona comercial"
        ElseIf baseId == -9
            Return "Península"
        ElseIf baseId == -10
            Return "Distrito"
        ElseIf baseId == -11
            Return "Centro urbano"
        ElseIf baseId == -12
            Return "Perfil urbano"
        ElseIf baseId == -13
            Return "Boston"
        ElseIf baseId == -14
            Return "Fábrica de ladrillo"
        ElseIf baseId == -15
            Return "Cúpula del Capitolio"
        ElseIf baseId == -16
            Return "Torre del reloj"
        ElseIf baseId == -17
            Return "Aguja de cristal"
        ElseIf baseId == -18
            Return "Puente en arco"
        ElseIf baseId == -19
            Return "Islas del puerto"
        ElseIf baseId == -20
            Return "Meandro del Charles"
        ElseIf baseId == -21
            Return "Cresta de la cantera"
        ElseIf baseId == -22
            Return "Cabo costero"
        ElseIf baseId == -23
            Return "Blue Hills"
        ElseIf baseId == -24
            Return "Delta del río"
        EndIf

    ElseIf pencil == "Matita" || caps == "Tappo" || caps == "Tappi"
        If generic == "Tree"
            Return "Albero"
        ElseIf generic == "Dead tree"
            Return "Albero secco"
        ElseIf generic == "Street lamp"
            Return "Lampione"
        ElseIf generic == "Desk lamp"
            Return "Lampada da scrivania"
        ElseIf generic == "Light fixture"
            Return "Lampada"
        ElseIf generic == "Oil lamp"
            Return "Lampada a olio"
        ElseIf generic == "Cardboard box"
            Return "Scatola di cartone"
        ElseIf generic == "Cart"
            Return "Carrello"
        ElseIf generic == "Tire"
            Return "Pneumatico"
        ElseIf generic == "Trash can"
            Return "Pattumiera"
        ElseIf generic == "Crate"
            Return "Cassa"
        ElseIf generic == "File box"
            Return "Scatola per documenti"
        ElseIf generic == "Car"
            Return "Auto"
        ElseIf generic == "Rubble"
            Return "Macerie"
        ElseIf generic == "Vehicle"
            Return "Veicolo"
        ElseIf generic == "Furniture"
            Return "Mobile"
        ElseIf generic == "Container"
            Return "Contenitore"
        ElseIf generic == "Structure"
            Return "Struttura"
        ElseIf generic == "Scenery"
            Return "Scenario"
        ElseIf generic == "Supply"
            Return "Scorta"
        ElseIf generic == "Gear"
            Return "Equipaggiamento"
        ElseIf generic == "House"
            Return "Casa"
        ElseIf generic == "Drive-in speaker"
            Return "Altoparlante del drive-in"
        ElseIf generic == "Barrel"
            Return "Barile"
        ElseIf baseId == -1
            Return "Case a schiera"
        ElseIf baseId == -2
            Return "Isolato"
        ElseIf baseId == -3
            Return "Scalo ferroviario"
        ElseIf baseId == -4
            Return "Stadio di baseball"
        ElseIf baseId == -5
            Return "Molo del porto"
        ElseIf baseId == -6
            Return "Centro storico"
        ElseIf baseId == -7
            Return "Lungomare"
        ElseIf baseId == -8
            Return "Zona commerciale"
        ElseIf baseId == -9
            Return "Penisola"
        ElseIf baseId == -10
            Return "Distretto"
        ElseIf baseId == -11
            Return "Centro città"
        ElseIf baseId == -12
            Return "Profilo urbano"
        ElseIf baseId == -13
            Return "Boston"
        ElseIf baseId == -14
            Return "Fabbrica in mattoni"
        ElseIf baseId == -15
            Return "Cupola del Campidoglio"
        ElseIf baseId == -16
            Return "Torre dell’orologio"
        ElseIf baseId == -17
            Return "Guglia di vetro"
        ElseIf baseId == -18
            Return "Ponte ad arco"
        ElseIf baseId == -19
            Return "Isole del porto"
        ElseIf baseId == -20
            Return "Ansa del Charles"
        ElseIf baseId == -21
            Return "Crinale della cava"
        ElseIf baseId == -22
            Return "Promontorio"
        ElseIf baseId == -23
            Return "Blue Hills"
        ElseIf baseId == -24
            Return "Delta del fiume"
        EndIf

    ElseIf pencil == "Lápis" || caps == "Tampa" || caps == "Tampinha" || caps == "Tampas"
        If generic == "Tree"
            Return "Árvore"
        ElseIf generic == "Dead tree"
            Return "Árvore seca"
        ElseIf generic == "Street lamp"
            Return "Poste de luz"
        ElseIf generic == "Desk lamp"
            Return "Luminária de mesa"
        ElseIf generic == "Light fixture"
            Return "Luminária"
        ElseIf generic == "Oil lamp"
            Return "Lamparina"
        ElseIf generic == "Cardboard box"
            Return "Caixa de papelão"
        ElseIf generic == "Cart"
            Return "Carrinho"
        ElseIf generic == "Tire"
            Return "Pneu"
        ElseIf generic == "Trash can"
            Return "Lixeira"
        ElseIf generic == "Crate"
            Return "Caixote"
        ElseIf generic == "File box"
            Return "Caixa de arquivos"
        ElseIf generic == "Car"
            Return "Carro"
        ElseIf generic == "Rubble"
            Return "Entulho"
        ElseIf generic == "Vehicle"
            Return "Veículo"
        ElseIf generic == "Furniture"
            Return "Móvel"
        ElseIf generic == "Container"
            Return "Recipiente"
        ElseIf generic == "Structure"
            Return "Estrutura"
        ElseIf generic == "Scenery"
            Return "Cenário"
        ElseIf generic == "Supply"
            Return "Suprimento"
        ElseIf generic == "Gear"
            Return "Equipamento"
        ElseIf generic == "House"
            Return "Casa"
        ElseIf generic == "Drive-in speaker"
            Return "Alto-falante do drive-in"
        ElseIf generic == "Barrel"
            Return "Barril"
        ElseIf baseId == -1
            Return "Casas geminadas"
        ElseIf baseId == -2
            Return "Quarteirão"
        ElseIf baseId == -3
            Return "Pátio ferroviário"
        ElseIf baseId == -4
            Return "Estádio de beisebol"
        ElseIf baseId == -5
            Return "Cais do porto"
        ElseIf baseId == -6
            Return "Centro histórico"
        ElseIf baseId == -7
            Return "Orla marítima"
        ElseIf baseId == -8
            Return "Zona central"
        ElseIf baseId == -9
            Return "Península"
        ElseIf baseId == -10
            Return "Distrito"
        ElseIf baseId == -11
            Return "Centro urbano"
        ElseIf baseId == -12
            Return "Horizonte urbano"
        ElseIf baseId == -13
            Return "Boston"
        ElseIf baseId == -14
            Return "Fábrica de tijolos"
        ElseIf baseId == -15
            Return "Cúpula do Capitólio"
        ElseIf baseId == -16
            Return "Torre do relógio"
        ElseIf baseId == -17
            Return "Agulha de vidro"
        ElseIf baseId == -18
            Return "Ponte em arco"
        ElseIf baseId == -19
            Return "Ilhas do porto"
        ElseIf baseId == -20
            Return "Curva do rio Charles"
        ElseIf baseId == -21
            Return "Crista da pedreira"
        ElseIf baseId == -22
            Return "Cabo costeiro"
        ElseIf baseId == -23
            Return "Blue Hills"
        ElseIf baseId == -24
            Return "Delta do rio"
        EndIf

    ElseIf pencil == "Ołówek" || caps == "Kapsel" || caps == "Kapsle"
        If generic == "Tree"
            Return "Drzewo"
        ElseIf generic == "Dead tree"
            Return "Martwe drzewo"
        ElseIf generic == "Street lamp"
            Return "Latarnia uliczna"
        ElseIf generic == "Desk lamp"
            Return "Lampka biurkowa"
        ElseIf generic == "Light fixture"
            Return "Oprawa oświetleniowa"
        ElseIf generic == "Oil lamp"
            Return "Lampa naftowa"
        ElseIf generic == "Cardboard box"
            Return "Pudło kartonowe"
        ElseIf generic == "Cart"
            Return "Wózek"
        ElseIf generic == "Tire"
            Return "Opona"
        ElseIf generic == "Trash can"
            Return "Kosz na śmieci"
        ElseIf generic == "Crate"
            Return "Skrzynia"
        ElseIf generic == "File box"
            Return "Pudło na dokumenty"
        ElseIf generic == "Car"
            Return "Samochód"
        ElseIf generic == "Rubble"
            Return "Gruz"
        ElseIf generic == "Vehicle"
            Return "Pojazd"
        ElseIf generic == "Furniture"
            Return "Mebel"
        ElseIf generic == "Container"
            Return "Pojemnik"
        ElseIf generic == "Structure"
            Return "Budowla"
        ElseIf generic == "Scenery"
            Return "Dekoracja"
        ElseIf generic == "Supply"
            Return "Zapas"
        ElseIf generic == "Gear"
            Return "Ekwipunek"
        ElseIf generic == "House"
            Return "Dom"
        ElseIf generic == "Drive-in speaker"
            Return "Głośnik kina samochodowego"
        ElseIf generic == "Barrel"
            Return "Beczka"
        ElseIf baseId == -1
            Return "Domy szeregowe"
        ElseIf baseId == -2
            Return "Kwartał zabudowy"
        ElseIf baseId == -3
            Return "Stacja rozrządowa"
        ElseIf baseId == -4
            Return "Stadion baseballowy"
        ElseIf baseId == -5
            Return "Molo portowe"
        ElseIf baseId == -6
            Return "Stare miasto"
        ElseIf baseId == -7
            Return "Nabrzeże"
        ElseIf baseId == -8
            Return "Śródmieście"
        ElseIf baseId == -9
            Return "Półwysep"
        ElseIf baseId == -10
            Return "Dzielnica"
        ElseIf baseId == -11
            Return "Centrum miasta"
        ElseIf baseId == -12
            Return "Panorama miasta"
        ElseIf baseId == -13
            Return "Boston"
        ElseIf baseId == -14
            Return "Ceglana fabryka"
        ElseIf baseId == -15
            Return "Kopuła Kapitolu"
        ElseIf baseId == -16
            Return "Wieża zegarowa"
        ElseIf baseId == -17
            Return "Szklana iglica"
        ElseIf baseId == -18
            Return "Most łukowy"
        ElseIf baseId == -19
            Return "Wyspy portowe"
        ElseIf baseId == -20
            Return "Zakole rzeki Charles"
        ElseIf baseId == -21
            Return "Grzbiet kamieniołomu"
        ElseIf baseId == -22
            Return "Przylądek"
        ElseIf baseId == -23
            Return "Blue Hills"
        ElseIf baseId == -24
            Return "Delta rzeki"
        EndIf

    ElseIf pencil == "Карандаш" || caps == "Крышка" || caps == "Крышки"
        If generic == "Tree"
            Return "Дерево"
        ElseIf generic == "Dead tree"
            Return "Сухое дерево"
        ElseIf generic == "Street lamp"
            Return "Уличный фонарь"
        ElseIf generic == "Desk lamp"
            Return "Настольная лампа"
        ElseIf generic == "Light fixture"
            Return "Светильник"
        ElseIf generic == "Oil lamp"
            Return "Масляная лампа"
        ElseIf generic == "Cardboard box"
            Return "Картонная коробка"
        ElseIf generic == "Cart"
            Return "Тележка"
        ElseIf generic == "Tire"
            Return "Шина"
        ElseIf generic == "Trash can"
            Return "Урна"
        ElseIf generic == "Crate"
            Return "Ящик"
        ElseIf generic == "File box"
            Return "Коробка для бумаг"
        ElseIf generic == "Car"
            Return "Автомобиль"
        ElseIf generic == "Rubble"
            Return "Обломки"
        ElseIf generic == "Vehicle"
            Return "Транспорт"
        ElseIf generic == "Furniture"
            Return "Мебель"
        ElseIf generic == "Container"
            Return "Контейнер"
        ElseIf generic == "Structure"
            Return "Постройка"
        ElseIf generic == "Scenery"
            Return "Декорация"
        ElseIf generic == "Supply"
            Return "Припасы"
        ElseIf generic == "Gear"
            Return "Снаряжение"
        ElseIf generic == "House"
            Return "Дом"
        ElseIf generic == "Drive-in speaker"
            Return "Динамик автокинотеатра"
        ElseIf generic == "Barrel"
            Return "Бочка"
        ElseIf baseId == -1
            Return "Таунхаусы"
        ElseIf baseId == -2
            Return "Городской квартал"
        ElseIf baseId == -3
            Return "Сортировочная станция"
        ElseIf baseId == -4
            Return "Бейсбольный стадион"
        ElseIf baseId == -5
            Return "Портовый пирс"
        ElseIf baseId == -6
            Return "Старый город"
        ElseIf baseId == -7
            Return "Набережная"
        ElseIf baseId == -8
            Return "Деловой район"
        ElseIf baseId == -9
            Return "Полуостров"
        ElseIf baseId == -10
            Return "Городской округ"
        ElseIf baseId == -11
            Return "Центр города"
        ElseIf baseId == -12
            Return "Панорама города"
        ElseIf baseId == -13
            Return "Бостон"
        ElseIf baseId == -14
            Return "Кирпичная фабрика"
        ElseIf baseId == -15
            Return "Купол Капитолия"
        ElseIf baseId == -16
            Return "Часовая башня"
        ElseIf baseId == -17
            Return "Стеклянный шпиль"
        ElseIf baseId == -18
            Return "Арочный мост"
        ElseIf baseId == -19
            Return "Острова в гавани"
        ElseIf baseId == -20
            Return "Излучина реки Чарльз"
        ElseIf baseId == -21
            Return "Гряда у карьера"
        ElseIf baseId == -22
            Return "Мыс"
        ElseIf baseId == -23
            Return "Блу-Хилс"
        ElseIf baseId == -24
            Return "Дельта реки"
        EndIf

    ElseIf pencil == "铅笔" || caps == "瓶盖"
        If generic == "Tree"
            Return "树木"
        ElseIf generic == "Dead tree"
            Return "枯树"
        ElseIf generic == "Street lamp"
            Return "路灯"
        ElseIf generic == "Desk lamp"
            Return "台灯"
        ElseIf generic == "Light fixture"
            Return "灯具"
        ElseIf generic == "Oil lamp"
            Return "油灯"
        ElseIf generic == "Cardboard box"
            Return "纸箱"
        ElseIf generic == "Cart"
            Return "手推车"
        ElseIf generic == "Tire"
            Return "轮胎"
        ElseIf generic == "Trash can"
            Return "垃圾桶"
        ElseIf generic == "Crate"
            Return "木箱"
        ElseIf generic == "File box"
            Return "文件箱"
        ElseIf generic == "Car"
            Return "汽车"
        ElseIf generic == "Rubble"
            Return "碎石"
        ElseIf generic == "Vehicle"
            Return "车辆"
        ElseIf generic == "Furniture"
            Return "家具"
        ElseIf generic == "Container"
            Return "容器"
        ElseIf generic == "Structure"
            Return "构筑物"
        ElseIf generic == "Scenery"
            Return "场景物件"
        ElseIf generic == "Supply"
            Return "补给品"
        ElseIf generic == "Gear"
            Return "装备"
        ElseIf generic == "House"
            Return "房屋"
        ElseIf generic == "Drive-in speaker"
            Return "汽车影院扬声器"
        ElseIf generic == "Barrel"
            Return "桶"
        ElseIf baseId == -1
            Return "联排住宅"
        ElseIf baseId == -2
            Return "街区"
        ElseIf baseId == -3
            Return "铁路调车场"
        ElseIf baseId == -4
            Return "棒球场"
        ElseIf baseId == -5
            Return "港口码头"
        ElseIf baseId == -6
            Return "老城区"
        ElseIf baseId == -7
            Return "滨水区"
        ElseIf baseId == -8
            Return "闹市区"
        ElseIf baseId == -9
            Return "半岛"
        ElseIf baseId == -10
            Return "行政区"
        ElseIf baseId == -11
            Return "市中心"
        ElseIf baseId == -12
            Return "城市天际线"
        ElseIf baseId == -13
            Return "波士顿"
        ElseIf baseId == -14
            Return "红砖工厂"
        ElseIf baseId == -15
            Return "州议会大厦穹顶"
        ElseIf baseId == -16
            Return "钟楼"
        ElseIf baseId == -17
            Return "玻璃尖塔"
        ElseIf baseId == -18
            Return "拱桥"
        ElseIf baseId == -19
            Return "港湾群岛"
        ElseIf baseId == -20
            Return "查尔斯河湾"
        ElseIf baseId == -21
            Return "采石场山脊"
        ElseIf baseId == -22
            Return "海岬"
        ElseIf baseId == -23
            Return "蓝山丘陵"
        ElseIf baseId == -24
            Return "河口三角洲"
        EndIf

    ElseIf caps == "瓶蓋"
        If generic == "Tree"
            Return "樹木"
        ElseIf generic == "Dead tree"
            Return "枯樹"
        ElseIf generic == "Street lamp"
            Return "路燈"
        ElseIf generic == "Desk lamp"
            Return "檯燈"
        ElseIf generic == "Light fixture"
            Return "燈具"
        ElseIf generic == "Oil lamp"
            Return "油燈"
        ElseIf generic == "Cardboard box"
            Return "紙箱"
        ElseIf generic == "Cart"
            Return "手推車"
        ElseIf generic == "Tire"
            Return "輪胎"
        ElseIf generic == "Trash can"
            Return "垃圾桶"
        ElseIf generic == "Crate"
            Return "木箱"
        ElseIf generic == "File box"
            Return "文件箱"
        ElseIf generic == "Car"
            Return "汽車"
        ElseIf generic == "Rubble"
            Return "瓦礫"
        ElseIf generic == "Vehicle"
            Return "車輛"
        ElseIf generic == "Furniture"
            Return "家具"
        ElseIf generic == "Container"
            Return "容器"
        ElseIf generic == "Structure"
            Return "建物"
        ElseIf generic == "Scenery"
            Return "場景物件"
        ElseIf generic == "Supply"
            Return "補給品"
        ElseIf generic == "Gear"
            Return "裝備"
        ElseIf generic == "House"
            Return "房屋"
        ElseIf generic == "Drive-in speaker"
            Return "汽車戲院喇叭"
        ElseIf generic == "Barrel"
            Return "桶"
        ElseIf baseId == -1
            Return "連棟住宅"
        ElseIf baseId == -2
            Return "街廓"
        ElseIf baseId == -3
            Return "鐵路調車場"
        ElseIf baseId == -4
            Return "棒球場"
        ElseIf baseId == -5
            Return "港區碼頭"
        ElseIf baseId == -6
            Return "舊城區"
        ElseIf baseId == -7
            Return "濱水區"
        ElseIf baseId == -8
            Return "鬧區"
        ElseIf baseId == -9
            Return "半島"
        ElseIf baseId == -10
            Return "行政區"
        ElseIf baseId == -11
            Return "市中心"
        ElseIf baseId == -12
            Return "城市天際線"
        ElseIf baseId == -13
            Return "波士頓"
        ElseIf baseId == -14
            Return "紅磚工廠"
        ElseIf baseId == -15
            Return "州議會大廈圓頂"
        ElseIf baseId == -16
            Return "鐘樓"
        ElseIf baseId == -17
            Return "玻璃尖塔"
        ElseIf baseId == -18
            Return "拱橋"
        ElseIf baseId == -19
            Return "港灣群島"
        ElseIf baseId == -20
            Return "查爾斯河灣"
        ElseIf baseId == -21
            Return "採石場山脊"
        ElseIf baseId == -22
            Return "海岬"
        ElseIf baseId == -23
            Return "藍山丘陵"
        ElseIf baseId == -24
            Return "河口三角洲"
        EndIf

    ElseIf pencil == "鉛筆" || pencil == "えんぴつ" || caps == "キャップ" || caps == "ボトルキャップ"
        If generic == "Tree"
            Return "木"
        ElseIf generic == "Dead tree"
            Return "枯れ木"
        ElseIf generic == "Street lamp"
            Return "街灯"
        ElseIf generic == "Desk lamp"
            Return "電気スタンド"
        ElseIf generic == "Light fixture"
            Return "照明器具"
        ElseIf generic == "Oil lamp"
            Return "オイルランプ"
        ElseIf generic == "Cardboard box"
            Return "段ボール箱"
        ElseIf generic == "Cart"
            Return "手押し車"
        ElseIf generic == "Tire"
            Return "タイヤ"
        ElseIf generic == "Trash can"
            Return "ゴミ箱"
        ElseIf generic == "Crate"
            Return "木箱"
        ElseIf generic == "File box"
            Return "書類箱"
        ElseIf generic == "Car"
            Return "自動車"
        ElseIf generic == "Rubble"
            Return "がれき"
        ElseIf generic == "Vehicle"
            Return "車両"
        ElseIf generic == "Furniture"
            Return "家具"
        ElseIf generic == "Container"
            Return "容器"
        ElseIf generic == "Structure"
            Return "建造物"
        ElseIf generic == "Scenery"
            Return "背景物"
        ElseIf generic == "Supply"
            Return "補給品"
        ElseIf generic == "Gear"
            Return "装備"
        ElseIf generic == "House"
            Return "家"
        ElseIf generic == "Drive-in speaker"
            Return "ドライブインのスピーカー"
        ElseIf generic == "Barrel"
            Return "樽"
        ElseIf baseId == -1
            Return "長屋"
        ElseIf baseId == -2
            Return "街区"
        ElseIf baseId == -3
            Return "操車場"
        ElseIf baseId == -4
            Return "野球場"
        ElseIf baseId == -5
            Return "港の桟橋"
        ElseIf baseId == -6
            Return "旧市街"
        ElseIf baseId == -7
            Return "臨海地区"
        ElseIf baseId == -8
            Return "繁華街"
        ElseIf baseId == -9
            Return "半島"
        ElseIf baseId == -10
            Return "行政区"
        ElseIf baseId == -11
            Return "都心"
        ElseIf baseId == -12
            Return "街のシルエット"
        ElseIf baseId == -13
            Return "ボストン"
        ElseIf baseId == -14
            Return "レンガ工場"
        ElseIf baseId == -15
            Return "州議事堂のドーム"
        ElseIf baseId == -16
            Return "時計塔"
        ElseIf baseId == -17
            Return "ガラスの尖塔"
        ElseIf baseId == -18
            Return "アーチ橋"
        ElseIf baseId == -19
            Return "港の島々"
        ElseIf baseId == -20
            Return "チャールズ川の蛇行部"
        ElseIf baseId == -21
            Return "採石場の尾根"
        ElseIf baseId == -22
            Return "海沿いの岬"
        ElseIf baseId == -23
            Return "ブルーヒルズ"
        ElseIf baseId == -24
            Return "三角州"
        EndIf
    EndIf
    Return generic
EndFunction
