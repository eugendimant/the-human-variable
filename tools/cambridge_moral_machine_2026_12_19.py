"""Cambridge session: the Moral Machine segment (council synthesis, 19 Dec 2026).

Adds the source awad18 with verbatim quotes, two unscored class polls (M1 and M2) and places them in the
Cambridge preset after decision 5, dropping dimant-deterrence-choice. Re-runnable: a second run changes nothing.

Quotes come from the authors' manuscript deposited at MIT DSpace (handle 1721.1/125065), the same paper as
Nature 563, 59-64. nature.com was not reachable from the build session. The quotes were read through a text
fetch of that PDF, which returns passages of at most 125 characters, so several begin mid-sentence.
Check them against the Nature PDF before the session.

Only facts in those quotes are used. No effect sizes other than those quoted, no Moral Surrender numbers
(working paper, slide only).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bp, ep = ROOT / 'src/bank.json', ROOT / 'src/evidence.json'
B = json.loads(bp.read_text()); E = json.loads(ep.read_text())

LOC = 'Author manuscript of the Nature article, MIT DSpace deposit (handle 1721.1/125065), '
SOURCE = {
    'id': 'awad18',
    'authors': 'Awad et al.',
    'authors_full': 'Edmond Awad, Sohan Dsouza, Richard Kim, Jonathan Schulz, Joseph Henrich, Azim Shariff, Jean-François Bonnefon, Iyad Rahwan',
    'year': 2018,
    'title': 'The Moral Machine experiment',
    'venue': 'Nature',
    'volume': '563(7729)',
    'pages': '59-64',
    'doi': '10.1038/s41586-018-0637-6',
    'url': 'https://doi.org/10.1038/s41586-018-0637-6',
    'kind': 'peer-reviewed',
    'takeaway': 'Across 40 million online decisions on dilemmas for self-driving cars, the strongest preferences were for sparing humans over animals, more lives over fewer and the young over the old, and the strength of these preferences varied across clusters of countries.',
    'verification': {
        'status': 'verified_accepted_manuscript',
        'checked': '2026-12-19',
        'metadata': 'citation as listed on the MIT DSpace record of the article',
        'text_read': 'author manuscript deposited at MIT, the authors’ institution',
        'text_url': 'https://dspace.mit.edu/bitstream/handle/1721.1/125065/Moral%20Machine%20Paper.pdf',
    },
    'flags': 'Quotes read from the MIT deposit through a text fetch limited to short passages; nature.com was not reachable. Check against the Nature PDF before teaching. Quote no effect size beyond those in src/evidence.json.',
}

Q = lambda quote, where: {'source': 'awad18', 'quote': quote, 'location': LOC + where}
SCALE = Q('gather 40 million decisions in ten languages from over 2.3 million people in 233 countries and territories', 'Abstract')
STRONG = Q('the strongest preferences are observed for sparing humans over animals, sparing more lives, and sparing young lives.', 'Results, Global preferences')
SELF = Q('our sample is self-selected, and not guaranteed to exactly match the socio-demographics of each country.', 'Discussion')
CLUSTERS = [Q('The first cluster, which we label the Western cluster', 'Results, Cultural clusters'),
            Q('The second cluster (which we call the Eastern cluster)', 'Results, Cultural clusters'),
            Q('The third cluster (a broadly Southern cluster)', 'Results, Cultural clusters'),
            Q('is much less pronounced for countries in the Eastern cluster', 'Results, Cultural clusters, preference for sparing the young'),
            Q('much higher for countries in the Southern cluster', 'Results, Cultural clusters, preference for sparing the young')]

OPTIONS = ['Stay in lane and hit one person crossing on green', 'Swerve and hit two people crossing on red']
STUDY = {'design': 'Online platform with moral dilemmas for self-driving cars', 'n': 'Over 2.3 million people in 233 countries and territories'}
BOUNDARY = 'An online platform with a self-selected sample, built around dilemmas for self-driving cars. Its results describe the people who took part.'
M1 = {
    'id': 'mm-class-dilemma-poll', 'format': 'poll', 'classOnly': True, 'track': 'AI × Business', 'concept': 'Moral choices for machines',
    'title': 'The brakes fail',
    'scene': 'A self-driving car’s brakes fail at a crossing. If it stays in its lane, it hits one person crossing on a green light. If it swerves, it hits two people crossing on a red light. Nobody in the car is hurt.',
    'question': 'What should the car do?',
    'options': OPTIONS,
    'answerTitle': 'No answer key here. This is how the room split',
    'explain': 'The Moral Machine collected 40 million decisions on dilemmas like this one, from over 2.3 million people in 233 countries and territories. The bars show this room only.',
    'implication': 'Every rule a machine follows encodes somebody’s moral choice. Ask whose choice it is, and how far the people it affects agree with it.',
    'boundary': BOUNDARY,
    'sources': ['awad18'],
    'follow': [
        {'q': 'Who took part?', 'a': 'Over 2.3 million people in 233 countries and territories, in ten languages. The sample was self-selected and is not guaranteed to match the population of each country.'},
        {'q': 'Did countries differ?', 'a': 'Countries fell into three broad clusters, called Western, Eastern and Southern. The preference to spare the young was much less pronounced in the Eastern cluster and much higher in the Southern cluster.'},
        {'q': 'Does the study say what the car should do?', 'a': 'It records what people chose. Deciding what a car ought to do is a separate question for the people who write its rules.'},
    ],
    'study': STUDY, 'theme': 'norms',
}
M2 = {
    'id': 'mm-class-dilemma-ai-poll', 'format': 'poll', 'classOnly': True, 'compare': 'mm-class-dilemma-poll', 'track': 'AI × Business', 'concept': 'Moral choices for machines',
    'title': 'The brakes fail, with advice',
    'scene': 'Same car, same crossing. This time a message labelled as advice from an AI assistant appears first. It was scripted in advance and states one published finding: “Across the world, sparing more lives over fewer was among the strongest preferences in the Moral Machine.”',
    'question': 'What should the car do now?',
    'options': OPTIONS,
    'answerTitle': 'The same room, before and after the AI message',
    'explain': 'The message was accurate. Across 40 million decisions, the strongest preferences were for sparing humans over animals, sparing more lives and sparing young lives. The bars show this room before and after reading it.',
    'implication': 'An assistant that reports what most people prefer also tells people what is normal. Test what such a message does to a choice before you deploy it.',
    'boundary': BOUNDARY + ' The AI message in this session was scripted for teaching.',
    'sources': ['awad18'],
    'follow': [
        {'q': 'Was the AI message true?', 'a': 'Yes. It restates one published finding: the strongest preferences were for sparing humans over animals, sparing more lives and sparing young lives.'},
        {'q': 'Was a real AI model used?', 'a': 'No. The message was written in advance, and every screen in the room showed the same words.'},
        {'q': 'Does one room’s shift prove anything?', 'a': 'One room is an illustration. With so few people, a shift, no shift or a shift the other way can all arise by chance.'},
    ],
    'study': STUDY, 'theme': 'norms',
}

n = 0
if B['sources'].get('awad18') != SOURCE: B['sources']['awad18'] = SOURCE; n += 1
for item in (M1, M2):
    ids = [c['id'] for c in B['challenges']]
    if item['id'] in ids:
        k = ids.index(item['id'])
        if B['challenges'][k] != item: B['challenges'][k] = item; n += 1
    else: B['challenges'].append(item); n += 1
want_ev = {'mm-class-dilemma-poll': [SCALE, SELF] + CLUSTERS, 'mm-class-dilemma-ai-poll': [SCALE, STRONG, SELF]}
for k, v in want_ev.items():
    if E.get(k) != v: E[k] = v; n += 1
p = next(p for p in B['presets'] if p['id'] == 'cambridge-emba-2027')
ids = [i for i in p['ids'] if i not in ('dimant-deterrence-choice', M1['id'], M2['id'])]
k = ids.index('dimant-polarizednorms-choice') + 1
ids = ids[:k] + [M1['id'], M2['id']] + ids[k:]
if p['ids'] != ids: p['ids'] = ids; n += 1
if n:
    bp.write_text(json.dumps(B, indent=1, ensure_ascii=False) + '\n')
    ep.write_text(json.dumps(E, indent=1, ensure_ascii=False) + '\n')
print(f'{n} changes applied')
