"""Curated French verb conjugation drill engine for high-frequency TCF verbs."""

import random
from dataclasses import dataclass

from tcf.sources.lexicon import Lexicon

TENSES: dict[str, str] = {
    "present": "Présent",
    "imparfait": "Imparfait",
    "passe_compose": "Passé composé",
    "plus_que_parfait": "Plus-que-parfait",
    "futur": "Futur simple",
    "conditionnel": "Conditionnel présent",
    "subjonctif": "Subjonctif présent",
    "imperatif": "Impératif présent",
}
PRONOUNS = ("je", "tu", "il/elle", "nous", "vous", "ils/elles")
_VOWELS = frozenset("aeiouyàâéèêëîïôùûüœæh")
_AVOIR_PRE = ("ai", "as", "a", "avons", "avez", "ont")
_AVOIR_IMP = ("avais", "avais", "avait", "avions", "aviez", "avaient")
_ETRE_PRE = ("suis", "es", "est", "sommes", "êtes", "sont")
_ETRE_IMP = ("étais", "étais", "était", "étions", "étiez", "étaient")
_REFL = ("me", "te", "se", "nous", "vous", "se")
_IMP_END = ("ais", "ais", "ait", "ions", "iez", "aient")
_FUT_END = ("ai", "as", "a", "ons", "ez", "ont")
_SUB_END = ("e", "es", "e", "ions", "iez", "ent")
_NO_IMPERATIVE = frozenset({"pouvoir", "devoir"})

TENSE_HINTS: dict[str, str] = {
    "present": "Thì hiện tại: kiểm tra đuôi ngôi và biến đổi gốc.",
    "imparfait": "Thì imparfait: gốc ngôi 'nous' hiện tại + -ais/-ais/-ait/-ions/-iez/-aient.",
    "passe_compose": "Passé composé: trợ động từ avoir/être + quá khứ phân từ.",
    "plus_que_parfait": "Plus-que-parfait: trợ động từ avoir/être ở imparfait + quá khứ phân từ.",
    "futur": "Futur simple: gốc tương lai + -ai/-as/-a/-ons/-ez/-ont.",
    "conditionnel": "Conditionnel: gốc tương lai + -ais/-ais/-ait/-ions/-iez/-aient.",
    "subjonctif": "Subjonctif présent (sau 'que'): gốc ngôi 'ils' + -e/-es/-e/-ions/-iez/-ent.",
    "imperatif": "Impératif: chỉ dùng 3 ngôi (tu), (nous), (vous); động từ -er bỏ -s ở ngôi tu.",
}


@dataclass(frozen=True, slots=True)
class VerbSpec:
    infinitive: str
    meaning_vi: str
    level: str
    present: tuple[str, str, str, str, str, str]
    aux: str  # "avoir" | "être"
    pp: str
    fut_stem: str
    imp_stem: str
    subj: tuple[str, str, str, str, str, str]
    reflexive: bool = False
    imp_forms: tuple[str, str, str] | None = None


def _imp(stem: str) -> tuple[str, str, str, str, str, str]:
    return tuple(f"{stem}{e}" for e in _IMP_END)  # type: ignore[return-value]


def _fut(stem: str) -> tuple[str, str, str, str, str, str]:
    return tuple(f"{stem}{e}" for e in _FUT_END)  # type: ignore[return-value]


def _cnd(stem: str) -> tuple[str, str, str, str, str, str]:
    return tuple(f"{stem}{e}" for e in _IMP_END)  # type: ignore[return-value]


def _subj_split(stem_sg: str, stem_pl: str) -> tuple[str, str, str, str, str, str]:
    return (
        f"{stem_sg}{_SUB_END[0]}",
        f"{stem_sg}{_SUB_END[1]}",
        f"{stem_sg}{_SUB_END[2]}",
        f"{stem_pl}{_SUB_END[3]}",
        f"{stem_pl}{_SUB_END[4]}",
        f"{stem_sg}{_SUB_END[5]}",
    )


def _subj_same(stem: str) -> tuple[str, str, str, str, str, str]:
    return _subj_split(stem, stem)


VERBS: tuple[VerbSpec, ...] = (
    # A2 (12 core verbs)
    VerbSpec("être", "thì, là, ở", "A2",
             ("suis", "es", "est", "sommes", "êtes", "sont"),
             "avoir", "été", "ser", "ét",
             ("sois", "sois", "soit", "soyons", "soyez", "soient"),
             imp_forms=("sois", "soyons", "soyez")),
    VerbSpec("avoir", "có", "A2",
             ("ai", "as", "a", "avons", "avez", "ont"),
             "avoir", "eu", "aur", "av",
             ("aie", "aies", "ait", "ayons", "ayez", "aient"),
             imp_forms=("aie", "ayons", "ayez")),
    VerbSpec("aller", "đi", "A2",
             ("vais", "vas", "va", "allons", "allez", "vont"),
             "être", "allé", "ir", "all",
             _subj_split("aill", "all"),
             imp_forms=("va", "allons", "allez")),
    VerbSpec("faire", "làm", "A2",
             ("fais", "fais", "fait", "faisons", "faites", "font"),
             "avoir", "fait", "fer", "fais",
             _subj_same("fass")),
    VerbSpec("pouvoir", "có thể", "A2",
             ("peux", "peux", "peut", "pouvons", "pouvez", "peuvent"),
             "avoir", "pu", "pourr", "pouv",
             _subj_same("puiss")),
    VerbSpec("vouloir", "muốn", "A2",
             ("veux", "veux", "veut", "voulons", "voulez", "veulent"),
             "avoir", "voulu", "voudr", "voul",
             _subj_split("veuill", "voul"),
             imp_forms=("veuille", "voulons", "veuillez")),
    VerbSpec("devoir", "phải", "A2",
             ("dois", "dois", "doit", "devons", "devez", "doivent"),
             "avoir", "dû", "devr", "dev",
             _subj_split("doiv", "dev")),
    VerbSpec("venir", "đến", "A2",
             ("viens", "viens", "vient", "venons", "venez", "viennent"),
             "être", "venu", "viendr", "ven",
             _subj_split("vienn", "ven")),
    VerbSpec("prendre", "lấy, đi (xe), ăn/uống", "A2",
             ("prends", "prends", "prend", "prenons", "prenez", "prennent"),
             "avoir", "pris", "prendr", "pren",
             _subj_split("prenn", "pren")),
    VerbSpec("parler", "nói chuyện", "A2",
             ("parle", "parles", "parle", "parlons", "parlez", "parlent"),
             "avoir", "parlé", "parler", "parl",
             _subj_same("parl")),
    VerbSpec("finir", "kết thúc, hoàn thành", "A2",
             ("finis", "finis", "finit", "finissons", "finissez", "finissent"),
             "avoir", "fini", "finir", "finiss",
             _subj_same("finiss")),
    VerbSpec("partir", "rời đi, khởi hành", "A2",
             ("pars", "pars", "part", "partons", "partez", "partent"),
             "être", "parti", "partir", "part",
             _subj_same("part")),
    # B1 (10 everyday & exam verbs)
    VerbSpec("savoir", "biết (kiến thức/kỹ năng)", "B1",
             ("sais", "sais", "sait", "savons", "savez", "savent"),
             "avoir", "su", "saur", "sav",
             _subj_same("sach"),
             imp_forms=("sache", "sachons", "sachez")),
    VerbSpec("voir", "nhìn thấy", "B1",
             ("vois", "vois", "voit", "voyons", "voyez", "voient"),
             "avoir", "vu", "verr", "voy",
             _subj_split("voi", "voy")),
    VerbSpec("dire", "nói (với ai)", "B1",
             ("dis", "dis", "dit", "disons", "dites", "disent"),
             "avoir", "dit", "dir", "dis",
             _subj_same("dis")),
    VerbSpec("mettre", "đặt, để, mặc", "B1",
             ("mets", "mets", "met", "mettons", "mettez", "mettent"),
             "avoir", "mis", "mettr", "mett",
             _subj_same("mett")),
    VerbSpec("sortir", "ra ngoài", "B1",
             ("sors", "sors", "sort", "sortons", "sortez", "sortent"),
             "être", "sorti", "sortir", "sort",
             _subj_same("sort")),
    VerbSpec("écrire", "viết", "B1",
             ("écris", "écris", "écrit", "écrivons", "écrivez", "écrivent"),
             "avoir", "écrit", "écrir", "écriv",
             _subj_same("écriv")),
    VerbSpec("lire", "đọc", "B1",
             ("lis", "lis", "lit", "lisons", "lisez", "lisent"),
             "avoir", "lu", "lir", "lis",
             _subj_same("lis")),
    VerbSpec("boire", "uống", "B1",
             ("bois", "bois", "boit", "buvons", "buvez", "boivent"),
             "avoir", "bu", "boir", "buv",
             _subj_split("boiv", "buv")),
    VerbSpec("connaître", "quen biết", "B1",
             ("connais", "connais", "connaît", "connaissons", "connaissez", "connaissent"),
             "avoir", "connu", "connaîtr", "connaiss",
             _subj_same("connaiss")),
    VerbSpec("attendre", "chờ đợi", "B1",
             ("attends", "attends", "attend", "attendons", "attendez", "attendent"),
             "avoir", "attendu", "attendr", "attend",
             _subj_same("attend")),
    # B2 (6 frequent reading/listening verbs)
    VerbSpec("croire", "tin rằng", "B2",
             ("crois", "crois", "croit", "croyons", "croyez", "croient"),
             "avoir", "cru", "croir", "croy",
             _subj_split("croi", "croy")),
    VerbSpec("recevoir", "nhận được", "B2",
             ("reçois", "reçois", "reçoit", "recevons", "recevez", "reçoivent"),
             "avoir", "reçu", "recevr", "recev",
             _subj_split("reçoiv", "recev")),
    VerbSpec("ouvrir", "mở", "B2",
             ("ouvre", "ouvres", "ouvre", "ouvrons", "ouvrez", "ouvrent"),
             "avoir", "ouvert", "ouvrir", "ouvr",
             _subj_same("ouvr")),
    VerbSpec("suivre", "theo dõi, đi theo", "B2",
             ("suis", "suis", "suit", "suivons", "suivez", "suivent"),
             "avoir", "suivi", "suivr", "suiv",
             _subj_same("suiv")),
    VerbSpec("vivre", "sống", "B2",
             ("vis", "vis", "vit", "vivons", "vivez", "vivent"),
             "avoir", "vécu", "vivr", "viv",
             _subj_same("viv")),
    VerbSpec("choisir", "chọn lựa", "B2",
             ("choisis", "choisis", "choisit", "choisissons", "choisissez", "choisissent"),
             "avoir", "choisi", "choisir", "choisiss",
             _subj_same("choisiss")),
    # 5 high-frequency reflexive verbs
    VerbSpec("se lever", "thức dậy, đứng dậy", "A2",
             ("lève", "lèves", "lève", "levons", "levez", "lèvent"),
             "être", "levé", "lèver", "lev",
             _subj_split("lèv", "lev"), reflexive=True,
             imp_forms=("lève", "levons", "levez")),
    VerbSpec("se reposer", "nghỉ ngơi", "A2",
             ("repose", "reposes", "repose", "reposons", "reposez", "reposent"),
             "être", "reposé", "reposer", "repos",
             _subj_same("repos"), reflexive=True,
             imp_forms=("repose", "reposons", "reposez")),
    VerbSpec("se sentir", "cảm thấy", "B1",
             ("sens", "sens", "sent", "sentons", "sentez", "sentent"),
             "être", "senti", "sentir", "sent",
             _subj_same("sent"), reflexive=True,
             imp_forms=("sens", "sentons", "sentez")),
    VerbSpec("s'inscrire", "đăng ký", "B1",
             ("inscris", "inscris", "inscrit", "inscrivons", "inscrivez", "inscrivent"),
             "être", "inscrit", "inscrir", "inscriv",
             _subj_same("inscriv"), reflexive=True,
             imp_forms=("inscris", "inscrivons", "inscrivez")),
    VerbSpec("se souvenir", "nhớ lại", "B2",
             ("souviens", "souviens", "souvient", "souvenons", "souvenez", "souviennent"),
             "être", "souvenu", "souviendr", "souven",
             _subj_split("souvienn", "souven"), reflexive=True,
             imp_forms=("souviens", "souvenons", "souvenez")),
)


@dataclass(frozen=True)
class ConjugationItem:
    verb: str
    meaning_vi: str
    level: str
    tense: str
    tense_label: str
    pronoun: str
    answer: str
    accepted: list[str]
    ipa: str | None
    hint_vi: str


def _with_refl(idx: int, form: str) -> str:
    pron = _REFL[idx]
    if pron in ("me", "te", "se") and form and form[0].lower() in _VOWELS:
        return f"{pron[0]}'{form}"
    return f"{pron} {form}"


def _format_pronoun(tense: str, idx: int, form: str, *, reflexive: bool = False) -> str:
    if tense == "imperatif":
        return f"({PRONOUNS[idx]})"
    starts_vowel = (not reflexive) and bool(form) and form[0].lower() in _VOWELS
    if tense == "subjonctif":
        if idx == 0:
            return "que j'" if starts_vowel else "que je"
        if idx == 2:
            return "qu'il/elle"
        if idx == 5:
            return "qu'ils/elles"
        return f"que {PRONOUNS[idx]}"
    if idx == 0 and starts_vowel:
        return "j'"
    return PRONOUNS[idx]


def _compound_être(
    aux_forms: tuple[str, str, str, str, str, str],
    pp: str,
    idx: int,
    *,
    reflexive: bool,
) -> tuple[str, list[str]]:
    aux = aux_forms[idx]
    if idx in (0, 1, 2):
        raw = [f"{aux} {pp}", f"{aux} {pp}e"]
    elif idx == 4:
        raw = [f"{aux} {pp}", f"{aux} {pp}e", f"{aux} {pp}s", f"{aux} {pp}es"]
    else:
        raw = [f"{aux} {pp}s", f"{aux} {pp}es"]
    accepted = [_with_refl(idx, f) for f in raw] if reflexive else raw
    return accepted[0], accepted


def _conjugate(verb: VerbSpec, tense: str, idx: int) -> tuple[str, list[str]]:
    if tense == "imperatif":
        imp_idx = (1, 3, 4).index(idx)
        if verb.imp_forms is not None:
            base = verb.imp_forms[imp_idx]
        else:
            raw = verb.present[idx]
            if idx == 1 and verb.infinitive.endswith("er") and raw.endswith("es"):
                base = raw[:-1]
            else:
                base = raw
        if verb.reflexive:
            suffix = ("-toi", "-nous", "-vous")[imp_idx]
            ans = f"{base}{suffix}"
        else:
            ans = base
        return ans, [ans]
    if tense == "present":
        ans = _with_refl(idx, verb.present[idx]) if verb.reflexive else verb.present[idx]
        return ans, [ans]
    if tense == "imparfait":
        base = _imp(verb.imp_stem)[idx]
        ans = _with_refl(idx, base) if verb.reflexive else base
        return ans, [ans]
    if tense == "futur":
        base = _fut(verb.fut_stem)[idx]
        ans = _with_refl(idx, base) if verb.reflexive else base
        return ans, [ans]
    if tense == "conditionnel":
        base = _cnd(verb.fut_stem)[idx]
        ans = _with_refl(idx, base) if verb.reflexive else base
        return ans, [ans]
    if tense == "subjonctif":
        base = verb.subj[idx]
        ans = _with_refl(idx, base) if verb.reflexive else base
        return ans, [ans]
    if tense == "plus_que_parfait":
        if verb.aux == "avoir" and not verb.reflexive:
            ans = f"{_AVOIR_IMP[idx]} {verb.pp}"
            return ans, [ans]
        return _compound_être(_ETRE_IMP, verb.pp, idx, reflexive=verb.reflexive)
    if verb.aux == "avoir" and not verb.reflexive:
        ans = f"{_AVOIR_PRE[idx]} {verb.pp}"
        return ans, [ans]
    return _compound_être(_ETRE_PRE, verb.pp, idx, reflexive=verb.reflexive)


@dataclass(frozen=True)
class VerbForm:
    pronoun: str
    form: str


@dataclass(frozen=True)
class VerbTable:
    infinitive: str
    meaning_vi: str
    level: str
    aux: str
    pp: str
    reflexive: bool
    tenses: dict[str, list[VerbForm]]


def all_verb_tables() -> list[VerbTable]:
    """Return full reference conjugation tables for every curated verb across all tenses."""
    tables: list[VerbTable] = []
    for verb in VERBS:
        tenses: dict[str, list[VerbForm]] = {}
        for tense in TENSES:
            if tense == "imperatif" and verb.infinitive in _NO_IMPERATIVE:
                continue
            indices = (1, 3, 4) if tense == "imperatif" else tuple(range(len(PRONOUNS)))
            forms: list[VerbForm] = []
            for idx in indices:
                answer, _accepted = _conjugate(verb, tense, idx)
                pronoun = _format_pronoun(tense, idx, answer, reflexive=verb.reflexive)
                forms.append(VerbForm(pronoun=pronoun, form=answer))
            tenses[tense] = forms
        tables.append(VerbTable(
            infinitive=verb.infinitive,
            meaning_vi=verb.meaning_vi,
            level=verb.level,
            aux=verb.aux,
            pp=verb.pp,
            reflexive=verb.reflexive,
            tenses=tenses,
        ))
    return tables


def generate_drills(
    *,
    level: str | None = None,
    tense: str | None = None,
    verb: str | None = None,
    count: int = 10,
    lexicon: Lexicon | None = None,
    seed: int | None = None,
) -> list[ConjugationItem]:
    """Return ``count`` randomized conjugation prompts matching optional filters."""
    if verb is not None:
        verbs = [v for v in VERBS if v.infinitive == verb]
    else:
        verbs = [v for v in VERBS if level is None or v.level == level]
    tenses = [tense] if tense in TENSES else list(TENSES)
    pool: list[tuple[VerbSpec, str, int]] = []
    for v in verbs:
        for t in tenses:
            if t == "imperatif":
                if v.infinitive in _NO_IMPERATIVE:
                    continue
                for i in (1, 3, 4):
                    pool.append((v, t, i))
            else:
                for i in range(len(PRONOUNS)):
                    pool.append((v, t, i))
    if not pool:
        return []
    rng = random.Random(seed)
    rng.shuffle(pool)
    items: list[ConjugationItem] = []
    for verb_spec, chosen_tense, idx in pool[:count]:
        answer, accepted = _conjugate(verb_spec, chosen_tense, idx)
        pronoun = _format_pronoun(chosen_tense, idx, answer, reflexive=verb_spec.reflexive)
        hint = TENSE_HINTS[chosen_tense]
        if chosen_tense in ("passe_compose", "plus_que_parfait") and (
            verb_spec.aux == "être" or verb_spec.reflexive
        ):
            hint = f"{hint} (chấp nhận cả giống đực/cái)"
        items.append(ConjugationItem(
            verb=verb_spec.infinitive,
            meaning_vi=verb_spec.meaning_vi,
            level=verb_spec.level,
            tense=chosen_tense,
            tense_label=TENSES[chosen_tense],
            pronoun=pronoun,
            answer=answer,
            accepted=accepted,
            ipa=lexicon.ipa_of(answer) if lexicon else None,
            hint_vi=hint,
        ))
    return items
