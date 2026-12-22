"""Loop 32 (22 Dec 2026): shorter scenes and options, one picture per claim, the word 'married' in Riyadh. Idempotent."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[1] / 'src/bank.json'; b = json.loads(p.read_text(encoding='utf-8')); D = {c['id']: c for c in b['challenges']}
D['civic-wallet-experts']['stage']['takeaway'] = 'Even economists missed the rise, so test before you roll out.'
D['dimant-proximity-estimate']['question'] = 'If the group that saw no choices gave 100, what did the group that saw choices give?'
D['misperceived-norms-support']['scene'] = 'Researchers anonymously asked 500 married men in Riyadh whether women should be allowed to work outside the home.'
c = D['dimant-polarizednorms-choice']
c['scene'] = 'US adults played a two-player game. Each put 0 to 4 into a shared pot. First they saw others’ choices: close together (a tight norm) or in two camps at the extremes.'
c['stage']['caption'] = ''; c['stage']['cite'] = 'Variance 1.26 and 2.68.'
D['mm-class-dilemma-ai-poll']['stage']['takeaway'] = 'When an AI reports what people prefer, it signals a norm.'
c = D['mm-class-dilemma-ai-poll']; c['implication'] = c['implication'].replace('it states a norm', 'it signals a norm')
D['biz05']['options'] = ['Light users with no face used more', 'Heavy users with a sad face used more', 'Heavy users with no face used more', 'Light users with a smiley face held steady']
c = D['dimant-deviant-choice']
c['scene'] = 'A player received money from an investor and chose how much to send back. Some faced a small fine for sending too little. Some saw a message about others. Sending back enough, called complying, was cheap in some rounds and costly in others.'
c['answerTitle'] = 'A fine plus “most think it’s right” helped when complying was cheap'
c['stage'].pop('pairs', None); c['stage']['groups'][0]['label'] = 'Share sent back when complying was cheap'
p.write_text(json.dumps(b, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
