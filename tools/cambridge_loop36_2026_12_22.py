"""Loops 34 to 36 (22 Dec 2026): shorter scenes and headlines, and donations described as an index, because on average both groups took money. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
def put(cid, **k):
    for f, v in k.items(): D[cid][f] = v
put('civic-wallet-rank', scene='Researchers gave ‘lost’ wallets to staff at banks, hotels, post offices and police stations. The wallets held no money, US$13.45 or US$94.15.')
put('civic-wallet-experts', scene='279 academic economists were asked how adding cash to a lost US wallet would change reporting.', answerTitle='Only 29% of economists expected a rise in reporting')
put('dimant-proximity-estimate', scene='Students could give to a charity, take from it or leave it alone. One group saw what peers had chosen in earlier rounds. Another group saw nothing.',
    question='If donations were 100 in the group that saw nothing, what were they in the other group?', answerTitle='Seeing peers’ choices cut donations by about 20%')
D['dimant-proximity-estimate']['stage']['question'] = 'Donations after seeing peers’ choices (100 without them)'
put('dimant-polarizednorms-choice', scene='US adults in pairs each put 0 to 4 into a shared pot. First they saw others’ choices: close together (a tight norm) or in two camps at the extremes.')
put('mm-class-dilemma-poll', scene='A self-driving car’s brakes fail. If it stays in its lane, it hits one person crossing on a green light. If it swerves, it hits two people crossing on a red light. Nobody in the car is hurt.')
put('mm-class-dilemma-ai-poll', scene='Same car, same crossing. An AI assistant reports what people chose on an online platform, the Moral Machine:')
put('biz05', scene='Cards on household doors compared each home’s electricity use with the neighbourhood average. Some added a smiley face for light users and a sad face for heavy users.')
put('dimant-deviant-choice', scene='Players held an investor’s money. Sending enough back (complying) was cheap in some rounds and costly in others. Some faced a small fine, a message about others, or both.', question='What clearly raised the share sent back?')
x = D['dimant-proximity-estimate']; x['stage'].update(takeaway='Showing what peers do can backfire.', brief='')
x['implication'] = 'Showing what peers do can backfire, so test it first. Test whether showing something personal about the others softens it. Here, showing who got a baseball question right did.'
D['civic-wallet-experts']['forecast']['claim'] = 'Fewer than a third of them predicted a rise.'
D['civic-wallet-experts']['stage']['said'] = ['Said fewer than a third', 'Said a third or more']
D['bz08']['stage']['said'] = ['Said it fell back', 'Said it did not']
x = D['bz08']; x['stage'].update(takeaway='A fine can turn a duty into a price.', brief=''); x['implication'] = 'A fine can turn a duty into a price that people simply pay. Before introducing one, ask what it will tell them.'
x = D['mm-class-dilemma-ai-poll']; x['implication'] = 'When an AI reports what most people prefer, it can set a norm. Test what such a message does to a choice before you deploy it.'; x['stage']['takeaway'] = 'When an AI reports what people prefer, it can set a norm.'
x = D['dimant-polarizednorms-choice']['stage']['groups'][0]; x['label'] = 'How far apart choices were'
D['dimant-deviant-choice']['stage']['groups'][0]['label'] = 'Share sent back when complying was cheap'
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
