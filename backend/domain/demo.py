"""Original fictional teaching fixtures. None are quotations from real works."""

from copy import deepcopy

DEMO_NOTE = "데모 데이터—실제 드라마 대사 아님"
DEMO_RIGHTS = {
    "auto_access": True,
    "display_excerpt": True,
    "translate": True,
    "send_to_llm": False,
    "persist_text": True,
    "retain_url": True,
    "export_text": True,
    "expires_at": None,
    "evidence_url": "/api/demo/rights",
    "note": "DramaLogue를 위해 직접 작성한 가상 문장입니다. 데모 표시·로컬 저장·내보내기를 허용합니다.",
}

_TITLES = {
    "en": [("가상의 등대", "The Imaginary Lighthouse"), ("느린 오후", "A Slow Afternoon"), ("우주 우편국", "The Orbit Post Office")],
    "ja": [("가상의 등대", "架空の灯台"), ("느린 오후", "ゆっくりした午後"), ("우주 우편국", "宇宙の郵便局")],
    "ko": [("가상의 등대", "가상의 등대"), ("느린 오후", "느린 오후"), ("우주 우편국", "우주 우편국")],
}


def get_demo_works() -> list[dict]:
    works = []
    for language, titles in _TITLES.items():
        for index, (title, original) in enumerate(titles, 1):
            identifier = f"demo-{language}-{index}"
            works.append({
                "id": identifier,
                "title": f"{title} ({language.upper()} 데모)",
                "original_title": original,
                "aliases": [title, original, "데모", "연습"],
                "media_type": "anime_series" if language == "ja" and index == 2 else "film" if index == 3 else "live_action_series",
                "countries": [{"en": "GB" if index == 2 else "US", "ja": "JP", "ko": "KR"}[language]],
                "original_language": language,
                "text_languages": [language],
                "year": None,
                "source_id": "dramalogue-demo",
                "source_url": f"/api/demo/{identifier}",
                "status": "demo",
                "verified_episode_count": None,
                "declared_episode_count": None,
                "is_demo": True,
                "provenance": {"all": "직접 작성한 가상 작품·연습 문장. 실제 작품·회차·제작국 정보가 아닙니다."},
                "assets": [{
                    "id": f"{identifier}-asset",
                    "work_id": identifier,
                    "source_id": "dramalogue-demo",
                    "language": language,
                    "kind": "demo",
                    "season": None,
                    "episode": None,
                    "episode_title": None,
                    "edition": "original-demo-v1",
                    "has_timecodes": False,
                    "accuracy": DEMO_NOTE,
                    "source_url": f"/api/demo/{identifier}",
                    "rights": deepcopy(DEMO_RIGHTS),
                }],
            })
    return works


# Sense ids are editorial metadata, not guesses from an arbitrary meaning string.
SENSES = {
    "en": {
        "light": [("light-brightness", "빛", ["밝음", "빛", "밝게 비추는 것", "illumination", "brightness"]), ("light-weight", "가벼운", ["가벼운", "무게가 가벼운", "가볍다", "not heavy"])],
        "run": [("run-move", "달리다", ["달리다", "뛰다", "뛰어서 가다", "run", "move fast"]), ("run-operate", "운영하다", ["운영하다", "경영하다", "operate"])],
        "hope": [("hope-wish", "희망", ["희망", "바라는 마음", "바라다", "hope"])],
    },
    "ja": {
        "光": [("light-brightness", "빛", ["빛", "밝음", "빛나다", "light"])],
        "走る": [("run-move", "달리다", ["달리다", "뛰다", "뛰어서 가다", "run"])],
        "希望": [("hope-wish", "희망", ["희망", "바라는 마음", "바라다", "hope"])],
    },
    "ko": {
        "빛": [("light-brightness", "밝음", ["밝음", "빛", "밝게 비추는 것", "light"])],
        "달리다": [("run-move", "뛰어서 가다", ["뛰어서 가다", "달리다", "뛰다", "run"]), ("run-attach", "매달려 있다", ["매달려 있다", "붙어 있다", "매달리다"])],
        "희망": [("hope-wish", "바라는 마음", ["바라는 마음", "희망", "바라다", "hope"])],
    },
}


def _line(language, index, number, word, sense_id, quote, explanation, *, context=None, supplement_type=None):
    return {
        "id": f"demo-{language}-{index}-{number}",
        "work_id": f"demo-{language}-{index}" if index else None,
        "language": language,
        "target_word": word,
        "sense_id": sense_id,
        "quote": quote,
        "explanation": explanation,
        "context": context,
        "supplement_type": supplement_type,
    }


DEMO_LINES = []

for number, (quote, explanation) in enumerate([
    ("The light by the door is our signal to come home.", "문 옆의 빛은 집으로 돌아오라는 신호예요. light는 눈에 보이는 빛을 뜻합니다."),
    ("I left a little light in the window for you.", "당신을 위해 창가에 작은 불빛을 남겨 두었어요."),
    ("The morning light makes this old room feel new.", "아침 햇빛 덕분에 오래된 방이 새롭게 느껴져요."),
    ("Can you see the light across the quiet harbor?", "조용한 항구 건너편의 불빛이 보이나요?"),
    ("We followed the light until the path became clear.", "길이 보일 때까지 우리는 빛을 따라갔어요."),
], 1):
    DEMO_LINES.append(_line("en", 1, number, "light", "light-brightness", quote, explanation, context="가상의 등대에서 친구들이 불빛을 길잡이로 삼는 연습 장면입니다."))
DEMO_LINES += [
    _line("en", 1, 6, "light", "light-weight", "This bag is light enough for the short walk.", "이 가방은 짧은 산책에 들고 가기 충분히 가벼워요. 무게에 관한 뜻입니다."),
    _line("en", 1, 7, "run", "run-move", "I run to the pier before the town wakes up.", "마을이 깨어나기 전에 부두까지 달려요."),
    _line("en", 1, 8, "run", "run-move", "She ran beside me until we reached the gate.", "문에 도착할 때까지 그녀가 옆에서 달렸어요. ran은 run의 과거형입니다."),
    _line("en", 1, 9, "run", "run-operate", "We run a small repair shop near the harbor.", "우리는 항구 근처에서 작은 수리점을 운영해요. 달리기와 다른 뜻입니다."),
    _line("en", 2, 1, "light", "light-brightness", "The light falls softly on the empty chair.", "빛이 빈 의자에 부드럽게 내려앉아요."),
    _line("en", 2, 2, "light", "light-brightness", "Let the light in before you open the letters.", "편지를 열기 전에 빛이 들어오게 해요."),
    _line("en", 2, 3, "run", "run-move", "We run along the river after work.", "퇴근 후 강을 따라 달려요."),
    _line("en", 3, 1, "light", "light-brightness", "A green light means the parcel has arrived.", "초록 불빛은 소포가 도착했다는 뜻이에요."),
    _line("en", 3, 2, "run", "run-move", "The courier runs from one door to the next.", "배달원이 문에서 다음 문으로 달려가요. runs는 run의 활용형입니다."),
]

for number, (quote, explanation) in enumerate([
    ("窓から入る光が、帰り道を教えてくれた。", "창으로 들어오는 빛이 돌아갈 길을 알려 주었어요."),
    ("遠くの光を見ながら、二人は静かに待った。", "멀리 있는 빛을 바라보며 두 사람이 조용히 기다렸어요."),
    ("朝の光で、この部屋が少し明るくなった。", "아침 햇빛으로 방이 조금 밝아졌어요."),
    ("あの光が消える前に、手紙を届けよう。", "저 불빛이 꺼지기 전에 편지를 전해요."),
    ("小さな光でも、暗い道では頼りになる。", "작은 빛도 어두운 길에서는 의지가 돼요."),
], 1):
    DEMO_LINES.append(_line("ja", 1, number, "光", "light-brightness", quote, explanation, context="가상의 등대 불빛을 바라보는 일본어 연습 장면입니다."))
DEMO_LINES += [
    _line("ja", 1, 6, "走る", "run-move", "毎朝、海まで走る時間が好きだ。", "매일 아침 바다까지 달리는 시간이 좋아요."),
    _line("ja", 1, 7, "走る", "run-move", "二人は門まで走った。", "두 사람이 문까지 달렸어요. 走った는 走る의 과거형입니다."),
    _line("ja", 2, 1, "光", "light-brightness", "午後の光が机を照らしている。", "오후의 빛이 책상을 비추고 있어요."),
    _line("ja", 2, 2, "走る", "run-move", "川沿いを走ると、考えがまとまる。", "강가를 달리면 생각이 정리돼요."),
    _line("ja", 3, 1, "光", "light-brightness", "緑の光は荷物が届いた合図だ。", "초록 불빛은 짐이 도착했다는 신호예요."),
]

for number, (quote, explanation) in enumerate([
    ("창문 사이로 들어온 빛이 편지 위에 머물렀어.", "빛은 물체를 볼 수 있게 하는 밝음을 뜻합니다."),
    ("저 작은 빛을 따라가면 부두가 나올 거야.", "멀리 보이는 불빛을 길잡이로 삼는다는 뜻입니다."),
    ("아침의 빛은 낡은 방도 새롭게 보여 줘.", "아침 햇빛 때문에 방이 다르게 보인다는 뜻입니다."),
    ("문 앞의 빛이 아직 켜져 있어서 안심했어.", "문 앞을 밝히는 불빛을 보고 마음을 놓았다는 뜻입니다."),
    ("빛이 닿는 곳에 의자를 놓아 줄래?", "밝은 곳으로 의자를 옮겨 달라는 뜻입니다."),
], 1):
    DEMO_LINES.append(_line("ko", 1, number, "빛", "light-brightness", quote, explanation, context="가상의 등대 주변에서 빛을 바라보는 한국어 연습 장면입니다."))
DEMO_LINES += [
    _line("ko", 1, 6, "달리다", "run-move", "우리는 바닷가를 향해 달리다 잠시 쉬었어.", "발을 빠르게 움직여 바닷가 쪽으로 갔다는 뜻입니다."),
    _line("ko", 1, 7, "달리다", "run-move", "그는 친구를 만나려고 부두까지 달렸다.", "달렸다는 달리다의 과거 활용형입니다."),
    _line("ko", 1, 8, "달리다", "run-attach", "가방에는 작은 열쇠가 달려 있다.", "달려 있다는 물건이 붙거나 매달려 있다는 뜻입니다. 뛰는 뜻과 다릅니다."),
    _line("ko", 2, 1, "빛", "light-brightness", "오후의 빛이 빈 의자에 내려앉았어.", "오후 햇빛이 의자를 비춘다는 뜻입니다."),
    _line("ko", 2, 2, "달리다", "run-move", "친구와 강을 따라 달리는 시간이 좋아.", "친구와 함께 뛰어가는 시간을 좋아한다는 뜻입니다."),
    _line("ko", 3, 1, "빛", "light-brightness", "초록색 빛이 켜지면 소포가 도착한 거야.", "초록 불빛을 도착 신호로 사용한다는 뜻입니다."),
]

_SUPPLEMENTS = {
    "en": [("Hope begins with a small step you can take today.", "희망은 오늘 할 수 있는 작은 한 걸음에서 시작됩니다."), ("Leave room for hope when you make tomorrow's plans.", "내일의 계획을 세울 때 희망이 들어갈 자리도 남겨 두세요."), ("We carry hope by helping someone try again.", "누군가 다시 도전하도록 도우며 희망을 이어 갑니다.")],
    "ja": [("希望は、今日できる小さな一歩から始まる。", "희망은 오늘 할 수 있는 작은 한 걸음에서 시작됩니다."), ("明日の計画には、希望の場所も残しておこう。", "내일의 계획에는 희망의 자리도 남겨 두세요."), ("誰かの再出発を助けると、希望がつながる。", "누군가의 새 출발을 도우면 희망이 이어집니다.")],
    "ko": [("희망은 오늘 할 수 있는 작은 한 걸음에서 시작돼.", "좋은 결과를 바라는 마음이 작은 실천에서 시작된다는 연습 문장입니다."), ("내일의 계획에는 희망이 머물 자리도 남겨 두자.", "앞날을 긍정적으로 바라는 마음을 뜻합니다."), ("다시 도전하는 친구를 도우며 희망을 이어 가자.", "다시 해 볼 수 있다는 기대를 함께 나눈다는 뜻입니다.")],
}
for language, rows in _SUPPLEMENTS.items():
    for number, (quote, explanation) in enumerate(rows, 1):
        DEMO_LINES.append(_line(language, 0, number, {"en": "hope", "ja": "希望", "ko": "희망"}[language], "hope-wish", quote, explanation, supplement_type="명언" if number == 1 else "격언"))


# These are editorial practice levels, not CEFR/JLPT/TOPIK classifications.
# Each item is deliberately an everyday sense; specialized/proper-name senses
# are not admitted simply because their surface word has a high frequency.
DEMO_EXPRESSIONS = {
    "en": [
        ("friend", "친구", "word", "low", "사람과 관계를 소개할 때 쓰는 기본 표현이에요.", "눈에 보이는 사람·관계를 가리키는 기본 단어예요."),
        ("take care", "잘 지내다; 몸조심하다", "idiom", "low", "헤어질 때 상대를 걱정하는 인사로 써요.", "짧고 정형화된 일상 인사 표현이에요."),
        ("awkward", "어색한", "word", "medium", "처음 만난 자리나 대화의 분위기를 설명할 때 써요.", "상황과 감정의 뉘앙스를 함께 이해해야 해요."),
        ("make sense", "이해가 되다", "idiom", "medium", "설명이나 계획이 이해되는지 이야기할 때 써요.", "단어 각각의 뜻보다 묶음의 뜻으로 이해해야 해요."),
        ("considerate", "다른 사람을 배려하는", "word", "high", "상대의 친절한 행동이나 태도를 구체적으로 말할 때 써요.", "단순한 친절과 상대의 상황을 헤아리는 태도를 구분해요."),
        ("on the same page", "서로 같은 생각이나 이해를 가진", "idiom", "high", "약속이나 공동 계획에 대한 이해를 맞출 때 써요.", "문자 그대로의 뜻과 다른 비유를 문맥에 맞게 이해해야 해요."),
    ],
    "ja": [
        ("友達", "친구", "word", "low", "친구를 소개하거나 함께할 일을 이야기할 때 써요.", "사람과 관계를 가리키는 기본 단어예요."),
        ("気をつける", "조심하다", "idiom", "low", "이동하거나 물건을 다룰 때 서로 주의를 당부해요.", "일상에서 반복되는 짧은 주의 표현이에요."),
        ("都合", "일정이나 사정", "word", "medium", "만날 시간이나 가능한 일정을 조율할 때 써요.", "주변 표현에 따라 일정·사정의 뜻을 구분해야 해요."),
        ("気にする", "신경 쓰다", "idiom", "medium", "작은 실수나 상대의 말을 마음에 두는 상황에서 써요.", "개별 단어가 아닌 묶음의 뜻으로 이해해야 해요."),
        ("気まずい", "어색하고 불편한", "word", "high", "다툼 뒤의 분위기나 불편한 만남을 설명할 때 써요.", "단순히 낯선 느낌과 관계에서 오는 불편함을 구분해요."),
        ("話が合う", "서로 이야기가 잘 통하다", "idiom", "high", "취향이나 관심사가 잘 맞는 사람을 이야기할 때 써요.", "맞다는 동사를 대화·관계의 비유로 이해해야 해요."),
    ],
    "ko": [
        ("약속", "앞으로 할 일을 서로 정함", "word", "low", "친구와 만날 시간이나 함께할 일을 정할 때 써요.", "구체적인 일상 활동을 가리키는 기본 단어예요."),
        ("잘 지내다", "별일 없이 생활하다", "idiom", "low", "안부를 묻거나 자신의 생활을 전할 때 써요.", "자주 반복하는 짧은 안부 표현이에요."),
        ("아쉽다", "바라던 만큼 되지 않아 서운하다", "word", "medium", "만남이 짧거나 기회를 놓쳤을 때 마음을 말해요.", "슬픔·후회와는 다른 감정의 뉘앙스를 이해해야 해요."),
        ("신경 쓰다", "마음에 두고 관심을 기울이다", "idiom", "medium", "약속이나 상대의 기분을 마음에 두는 상황에서 써요.", "신경이라는 단어의 전문적 뜻이 아닌 일상 관용 표현이에요."),
        ("미묘하다", "작은 차이가 있어 분명하게 설명하기 어렵다", "word", "high", "분위기나 감정의 작은 차이를 설명할 때 써요.", "명확한 좋고 나쁨보다 섬세한 차이를 표현하는 말이에요."),
        ("눈치 보다", "다른 사람의 반응이나 기분을 살피다", "idiom", "high", "의견을 말하기 전 상대의 반응을 살피는 상황에서 써요.", "관계와 분위기에 따라 달라지는 간접적인 의미를 이해해야 해요."),
    ],
}

# Original practice sentences in three separate fictional settings. These are
# not downloaded transcripts and are never attached to real catalogue works.
_EXPRESSION_LINES = {
    "en": [
        ["My friend is waiting beside the lighthouse.", "Take care on your way home from the harbor.", "The silence after our argument felt awkward.", "Does this plan to meet by the gate make sense?", "It was considerate of you to bring an extra coat.", "Before we fix the lamp, let's make sure we're on the same page."],
        ["A friend brought fresh bread for our afternoon tea.", "Take care, and come back for tea soon.", "I felt awkward arriving before everyone else.", "Your explanation of the new bus route does make sense.", "Thank you for being considerate when I needed some quiet.", "Are we on the same page about Saturday's picnic?"],
        ["My friend sent a parcel to the orbit post office.", "Take care while you carry that heavy box.", "Calling the wrong name at the counter was awkward.", "Does sending the parcel tomorrow make sense?", "That was considerate of you to let the tired courier sit down.", "Let's check that we're on the same page about the delivery."],
    ],
    "ja": [
        ["友達が灯台の入口で待っている。", "暗い階段では足元に気をつけることが大切だ。", "明日の都合を教えてくれる？", "小さな失敗をそんなに気にすることはないよ。", "けんかの後は、少し気まずい空気だった。", "海が好きな彼とは話が合う。"],
        ["今日は友達とお茶を飲む。", "熱いお茶を運ぶときは気をつけるようにしている。", "都合のいい日に、また遊びに来てね。", "席の順番を気にする人はここにはいないよ。", "名前を間違えて、気まずい気持ちになった。", "本の好みが似ているので、彼女とは話が合う。"],
        ["遠くの友達から小包が届いた。", "荷物を持ち上げるときは腰に気をつけるようにしている。", "受け取りの都合を先に聞いておこう。", "箱の小さな傷を気にする必要はないよ。", "送り先を聞き直すのは少し気まずい。", "配達員とは旅行の話が合う。"],
    ],
    "ko": [
        ["친구와 부두에서 만나기로 약속을 했어.", "나는 바닷가 마을에서 잘 지내고 있어.", "벌써 집에 가야 한다니 아쉽다.", "친구가 길을 잃을까 신경 쓰느라 잠깐 나왔어.", "오늘 두 사람 사이의 분위기가 미묘하다.", "친구 눈치 보지 말고 네 생각을 말해 봐."],
        ["내일 차를 마시자는 약속을 기억해.", "오랜만이야, 요즘도 잘 지내니?", "함께 마실 차가 다 떨어져서 아쉽다.", "작은 실수는 너무 신경 쓰지 마.", "두 종류의 차는 향의 차이가 미묘하다.", "손님 눈치 보느라 차가 식는 줄도 몰랐어."],
        ["소포를 오늘 보내겠다는 약속을 지키고 싶어.", "편지에는 멀리서도 잘 지낸다고 적혀 있어.", "친구에게 직접 전하지 못해서 아쉽다.", "주소가 지워질까 신경 쓰느라 한 번 더 확인했어.", "받는 사람의 표정이 미묘하다.", "뒤에 선 사람 눈치 보지 말고 주소를 확인해."],
    ],
}

for _language, _expressions in DEMO_EXPRESSIONS.items():
    for _position, (_word, _meaning, _kind, _level, _daily, _difficulty) in enumerate(_expressions):
        _sense = f"everyday-{_language}-{_position}"
        SENSES[_language][_word] = [(_sense, _meaning, [])]
        for _work_index, _sentences in enumerate(_EXPRESSION_LINES[_language], 1):
            DEMO_LINES.append(_line(
                _language, _work_index, 100 + _position, _word, _sense,
                _sentences[_position], f"{_word}: {_meaning}. {_daily}",
                context="DramaLogue가 직접 작성한 일상 대화 연습 장면입니다. 실제 작품 장면이 아닙니다.",
            ))


ENGLISH_DEMO_MEANINGS = {
    "light-brightness": "illumination", "light-weight": "not heavy",
    "run-move": "to move on foot at speed", "run-operate": "to manage a business",
    "run-attach": "to hang from something", "hope-wish": "a wish for something good to happen",
    "everyday-en-0": "a person you know and like", "everyday-en-1": "stay safe and well",
    "everyday-en-2": "socially uncomfortable", "everyday-en-3": "to be understandable",
    "everyday-en-4": "thoughtful about other people's needs", "everyday-en-5": "to have a shared understanding",
    "everyday-ja-0": "a friend", "everyday-ja-1": "to be careful",
    "everyday-ja-2": "availability or circumstances", "everyday-ja-3": "to worry about something",
    "everyday-ja-4": "awkward or uneasy", "everyday-ja-5": "to enjoy talking with someone",
    "everyday-ko-0": "a promise or an arrangement", "everyday-ko-1": "to be doing well",
    "everyday-ko-2": "to feel disappointed that something fell short",
    "everyday-ko-3": "to pay attention to something", "everyday-ko-4": "subtle or difficult to pin down",
    "everyday-ko-5": "to watch how other people react",
}

ENGLISH_DEMO_CONTEXTS = {
    "가상의 등대에서 친구들이 불빛을 길잡이로 삼는 연습 장면입니다.":
        "In this fictional lighthouse scene, friends use a light to find their way home.",
    "가상의 등대 불빛을 바라보는 일본어 연습 장면입니다.":
        "The characters are watching the light from a fictional lighthouse.",
    "가상의 등대 주변에서 빛을 바라보는 한국어 연습 장면입니다.":
        "The characters look at a light near a fictional lighthouse.",
    "DramaLogue가 직접 작성한 일상 대화 연습 장면입니다. 실제 작품 장면이 아닙니다.":
        "An everyday conversation written by DramaLogue for this fictional setting.",
}


def get_demo_lines() -> list[dict]:
    return deepcopy(DEMO_LINES)
