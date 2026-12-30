"""Exercise the real label PEX using simulated game names and no game process.

Use python -B test/district_labels.py with CAPRICA set or pass --pex PATH.
The shared interpreter reads Arcade fixtures. Compilation is temporary.
"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import mechanics as core
from pap import CAP

PENCIL, CAPS = 0x059AF8, 0x00000F
PROBES = {
    "en": ("Pencil", "Bottlecap"), "ko": ("연필", "병뚜껑"), "de": ("Bleistift", "Kronkorken"),
    "fr": ("Crayon", "Capsule"), "es": ("Lápiz", "Chapa"), "it": ("Matita", "Tappo"),
    "pt": ("Lápis", "Tampa"), "pl": ("Ołówek", "Kapsel"), "ru": ("Карандаш", "Крышка"),
    "zhcn": ("铅笔", "瓶盖"), "zhtw": ("鉛筆", "瓶蓋"), "ja": ("鉛筆", "キャップ"),
}
STREET_IDS = (
    (0x03A63F, 0x03A640, 0x03A641, 0x063874, 0x0E3AAB, 0x0E3AAC),
    (0x189160, 0x1A594B, 0x1A594C),
    (0x18B21C, 0x18B21D, 0x18B21E, 0x1AE1F9),
    (0x1A77E9, 0x1A77EE, 0x1A77F1, 0x1A77F3, 0x1A780B, 0x1A781C, 0x1A784B, 0x1AAE03, 0x1AAE04, 0x1AAE05, 0x1AAE06),
)
STREET_NAMES = {
    "en": ("Tire", "Trash can", "Crate", "File box"),
    "ko": ("타이어", "쓰레기통", "나무 상자", "서류 상자"),
    "de": ("Reifen", "Mülleimer", "Holzkiste", "Aktenbox"),
    "fr": ("Pneu", "Poubelle", "Caisse", "Boîte d'archives"),
    "es": ("Neumático", "Cubo de basura", "Cajón", "Archivador"),
    "it": ("Pneumatico", "Pattumiera", "Cassa", "Scatola per documenti"),
    "pt": ("Pneu", "Lixeira", "Caixote", "Caixa de arquivos"),
    "pl": ("Opona", "Kosz na śmieci", "Skrzynia", "Pudło na dokumenty"),
    "ru": ("Шина", "Урна", "Ящик", "Коробка для бумаг"),
    "zhcn": ("轮胎", "垃圾桶", "木箱", "文件箱"),
    "zhtw": ("輪胎", "垃圾桶", "木箱", "文件箱"),
    "ja": ("タイヤ", "ゴミ箱", "木箱", "書類箱"),
}
SMALL_PROPS = {
    "en": ("Desk lamp", "Light fixture", "Oil lamp", "Cardboard box", "Cart"),
    "ko": ("탁상등", "조명 기구", "석유 램프", "골판지 상자", "손수레"),
    "de": ("Schreibtischlampe", "Leuchte", "Öllampe", "Pappkarton", "Handwagen"),
    "fr": ("Lampe de bureau", "Luminaire", "Lampe à huile", "Boîte en carton", "Chariot"),
    "es": ("Lámpara de escritorio", "Luminaria", "Lámpara de aceite", "Caja de cartón", "Carrito"),
    "it": ("Lampada da scrivania", "Lampada", "Lampada a olio", "Scatola di cartone", "Carrello"),
    "pt": ("Luminária de mesa", "Luminária", "Lamparina", "Caixa de papelão", "Carrinho"),
    "pl": ("Lampka biurkowa", "Oprawa oświetleniowa", "Lampa naftowa", "Pudło kartonowe", "Wózek"),
    "ru": ("Настольная лампа", "Светильник", "Масляная лампа", "Картонная коробка", "Тележка"),
    "zhcn": ("台灯", "灯具", "油灯", "纸箱", "手推车"),
    "zhtw": ("檯燈", "燈具", "油燈", "紙箱", "手推車"),
    "ja": ("電気スタンド", "照明器具", "オイルランプ", "段ボール箱", "手押し車"),
}
# IDs -1 through -24 in order. The thirteenth label is the name fallback for Boston.
LABELS = {
    "en": "Row houses|City block|Rail yard|Ballpark|Harbor pier|Old town|"
          "Waterfront|Downtown|Peninsula|Borough|City center|Skyline|Boston|"
          "Brick mill|State House dome|Clock tower|Glass spire|Arch bridge|Harbor islands|Charles River bend|Quarry ridge|Coastal cape|Blue Hills|River delta",
    "ko": "연립주택|시가지 한 블록|철도 조차장|야구장|항구 부두|구시가지|"
          "해안 지구|번화가|반도|자치구|도심|도시 스카이라인|보스턴|"
          "벽돌 공장|주의사당 돔|시계탑|유리 첨탑|아치교|항구의 섬들|찰스강 굽이|채석장 능선|해안 곶|블루 힐스|삼각주",
    "de": "Reihenhäuser|Häuserblock|Rangierbahnhof|Baseballstadion|Hafenpier|Altstadt|"
          "Uferpromenade|Innenstadt|Halbinsel|Stadtbezirk|Stadtzentrum|Stadtsilhouette|Boston|"
          "Backsteinfabrik|Kuppel des Kapitols|Uhrturm|Glaswolkenkratzer|Bogenbrücke|Hafeninseln|Schleife des Charles River|Steinbruchkamm|Kap|Blue Hills|Flussdelta",
    "fr": "Maisons mitoyennes|Îlot urbain|Gare de triage|Stade de baseball|Quai du port|Vieille ville|"
          "Front de mer|Quartier commerçant|Péninsule|Arrondissement|Centre-ville|Silhouette urbaine|Boston|"
          "Usine en briques|Dôme du Capitole|Tour de l’horloge|Flèche de verre|Pont en arc|Îles du port|Méandre de la Charles|Crête de la carrière|Cap rocheux|Blue Hills|Delta",
    "es": "Casas adosadas|Manzana|Patio ferroviario|Estadio de béisbol|Muelle del puerto|Casco antiguo|"
          "Frente marítimo|Zona comercial|Península|Distrito|Centro urbano|Perfil urbano|Boston|"
          "Fábrica de ladrillo|Cúpula del Capitolio|Torre del reloj|Aguja de cristal|Puente en arco|Islas del puerto|Meandro del Charles|Cresta de la cantera|Cabo costero|Blue Hills|Delta del río",
    "it": "Case a schiera|Isolato|Scalo ferroviario|Stadio di baseball|Molo del porto|Centro storico|"
          "Lungomare|Zona commerciale|Penisola|Distretto|Centro città|Profilo urbano|Boston|"
          "Fabbrica in mattoni|Cupola del Campidoglio|Torre dell’orologio|Guglia di vetro|Ponte ad arco|Isole del porto|Ansa del Charles|Crinale della cava|Promontorio|Blue Hills|Delta del fiume",
    "pt": "Casas geminadas|Quarteirão|Pátio ferroviário|Estádio de beisebol|Cais do porto|Centro histórico|"
          "Orla marítima|Zona central|Península|Distrito|Centro urbano|Horizonte urbano|Boston|"
          "Fábrica de tijolos|Cúpula do Capitólio|Torre do relógio|Agulha de vidro|Ponte em arco|Ilhas do porto|Curva do rio Charles|Crista da pedreira|Cabo costeiro|Blue Hills|Delta do rio",
    "pl": "Domy szeregowe|Kwartał zabudowy|Stacja rozrządowa|Stadion baseballowy|Molo portowe|Stare miasto|"
          "Nabrzeże|Śródmieście|Półwysep|Dzielnica|Centrum miasta|Panorama miasta|Boston|"
          "Ceglana fabryka|Kopuła Kapitolu|Wieża zegarowa|Szklana iglica|Most łukowy|Wyspy portowe|Zakole rzeki Charles|Grzbiet kamieniołomu|Przylądek|Blue Hills|Delta rzeki",
    "ru": "Таунхаусы|Городской квартал|Сортировочная станция|Бейсбольный стадион|Портовый пирс|Старый город|"
          "Набережная|Деловой район|Полуостров|Городской округ|Центр города|Панорама города|Бостон|"
          "Кирпичная фабрика|Купол Капитолия|Часовая башня|Стеклянный шпиль|Арочный мост|Острова в гавани|Излучина реки Чарльз|Гряда у карьера|Мыс|Блу-Хилс|Дельта реки",
    "zhcn": "联排住宅|街区|铁路调车场|棒球场|港口码头|老城区|"
          "滨水区|闹市区|半岛|行政区|市中心|城市天际线|波士顿|"
          "红砖工厂|州议会大厦穹顶|钟楼|玻璃尖塔|拱桥|港湾群岛|查尔斯河湾|采石场山脊|海岬|蓝山丘陵|河口三角洲",
    "zhtw": "連棟住宅|街廓|鐵路調車場|棒球場|港區碼頭|舊城區|"
          "濱水區|鬧區|半島|行政區|市中心|城市天際線|波士頓|"
          "紅磚工廠|州議會大廈圓頂|鐘樓|玻璃尖塔|拱橋|港灣群島|查爾斯河灣|採石場山脊|海岬|藍山丘陵|河口三角洲",
    "ja": "長屋|街区|操車場|野球場|港の桟橋|旧市街|"
          "臨海地区|繁華街|半島|行政区|都心|街のシルエット|ボストン|"
          "レンガ工場|州議事堂のドーム|時計塔|ガラスの尖塔|アーチ橋|港の島々|チャールズ川の蛇行部|採石場の尾根|海沿いの岬|ブルーヒルズ|三角州",
}


def compile_labels():
    with TemporaryDirectory(prefix="scrap-roll-labels-") as tmp:
        work = Path(tmp)
        (work / "flags.flg").write_text("Flag Hidden 0\n", encoding="utf8")
        (work / "ScriptObject.psc").write_text("Scriptname ScriptObject Native\n", encoding="utf8")
        (work / "Game.psc").write_text("Scriptname Game Native\n"
                                      "Form Function GetForm(Int id) Global Native\n", encoding="utf8")
        (work / "Form.psc").write_text("Scriptname Form Native\n"
                                      "String Function GetName() Native\n", encoding="utf8")
        source = core.ROOT / "papyrus/ScrapRollLabels.psc"
        shutil.copyfile(source, work / source.name)
        cmd = [str(CAP.resolve() if CAP.is_file() else CAP), "-g", "fallout4", "-r", "--final",
               "--enable-debug-info=0", "-f", "flags.flg", "--async-read=0", "--async-write=0",
               source.name]
        result = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(result.stdout.decode("utf8", "replace"))
        return core.Pex((work / "ScrapRollLabels.pex").read_bytes())


class Reader(core.Sim):
    def __init__(self, script, pencil, caps):
        self.script = script
        self.state = {}
        self.names = {PENCIL: pencil, CAPS: caps}

    def static(self, cls, fn, args):
        assert cls.lower() == "game" and fn == "GetForm" and len(args) == 1
        fid = args[0]
        assert fid in self.names and fid not in self.probes, (fn, fid)
        self.probes.append(fid)
        return None if self.names[fid] is None else fid

    def method(self, obj, fn, args):
        assert fn == "GetName" and not args and obj in self.probes
        return self.names[obj]

    def check(self, number, key, expected):
        self.probes = []
        name = self.execute(self.script, "Resolve", (number, key))
        assert name == expected, (self.names, number, key, expected, name)
        assert self.probes == ([PENCIL] if self.names[PENCIL] == "연필" else [PENCIL, CAPS])


def district_cases(script):
    assert PROBES.keys() == LABELS.keys() == SMALL_PROPS.keys()
    for lang, (pencil, caps) in PROBES.items():
        names = LABELS[lang].split("|")
        assert len(names) == len(set(names)) == 24 and all(names)
        # Missing first probe, normal game, or supported fan patch using English settings.
        variants = [(pencil, caps), (None, caps)]
        if lang != "zhtw":  # Traditional Chinese and Japanese share the same pencil spelling.
            variants.append((pencil, None))
        if lang == "ko":
            variants.extend((("Pencil", "병뚜껑"), ("연필", "Bottlecap"), ("Pencil", "캡")))
        if lang == "en":
            variants.extend(((None, None), ("Unknown item", "Unknown currency")))
        for probes in variants:
            reader = Reader(script, *probes)
            for group, expected in zip(STREET_IDS, STREET_NAMES[lang], strict=True):
                for fid in group:
                    reader.check(fid, "Scenery", expected)
            for source, expected in zip(SMALL_PROPS['en'], SMALL_PROPS[lang], strict=True):
                reader.check(0, source, expected)
            for i, expected in enumerate(names, 1):
                for generic in ("", "Scenery", "Tree"):
                    reader.check(-i, generic, expected)
            for fid in (0, -25, -2**31, 0x1DE6F5):
                reader.check(fid, "Keep the supplied name", "Keep the supplied name")


def stock_cases(script):
    english = Reader(script, *PROBES["en"])
    korean = Reader(script, *PROBES["ko"])
    for fid, en, ko in ((0x018CD4, "Barrel", "드럼통"), (0x183D03, "Drive-in speaker", "자동차 극장 스피커"),
                        (0x04A071, "Tree", "나무"), (0x1236B6, "Dead tree", "고사목"),
                        (0x086215, "Street lamp", "가로등"), (0x054CB0, "Car", "자동차"),
                        (0x0BAFB0, "Rubble", "잔해")):
        english.check(fid, "Scenery", en)
        korean.check(fid, "Scenery", ko)
    for generic, en, ko in (("Lamp", "Street lamp", "가로등"), ("Snag", "Dead tree", "고사목"),
                            ("Gear", "Gear", "장비"), ("", "Scenery", "배경 소품")):
        english.check(0, generic, en)
        korean.check(0, generic, ko)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pex", type=Path)
    args = parser.parse_args()
    script = core.Pex(args.pex.read_bytes()) if args.pex else compile_labels()
    assert script.name == "ScrapRollLabels" and not script.variables
    assert list(script.functions) == ["Resolve"]
    ret, params = script.functions["Resolve"][:2]
    assert ret == "String" and params == [("baseId", "Int"), ("generic", "String")]
    district_cases(script)
    stock_cases(script)
    calls = core.CALLS[script.name, "Resolve"]
    print(f"Passed {calls:,} label calls covering 24 district IDs, {len(LABELS)} locales and legacy labels.")


if __name__ == "__main__":
    main()
