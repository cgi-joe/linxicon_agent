# Cost estimate for docs/research/openrouter-models-cost.md. Prices in USD per 1M tokens (OpenRouter, 2026-11-16).
T=20; DAILY=19; DEMO=300; REGEN=1.3
JEV=0.042e-6; JEV_TOK_TURN=10*(800+200)
# per-turn LLM (calls, input, output)
gens={'a':(1.0,1000,20),'b':(1.0,1200,150),'c':(REGEN,1500,250),'J':(REGEN,1500,200)}
KB_IN=1000  # extra prompt tokens when a KB is in context
KB_UPD=(3000,500)  # one end-of-game KB-update call, learning conditions
models={'anthropic/claude-haiku-5.5':(0.10,0.50),'openai/gpt-5.6-luna':(0.20,1.20),
 'google/gemini-3.1-flash-lite':(0.25,1.50),'anthropic/claude-sonnet-5.5':(2.0,10.0)}
def game(g,kb_in,kb_learn,pin,pout,reason=0):
    c,i,o=gens[g]
    llm=T*c*((i+kb_in)*pin+(o+reason)*pout)/1e6
    if kb_learn: llm+=(KB_UPD[0]*pin+(KB_UPD[1]+reason)*pout)/1e6
    jev=T*REGEN*JEV_TOK_TURN*JEV if g=='J' else 0
    return llm,jev
# KB conditions: (kb in prompt?, learns at end of a Daily game?)
kbc={'off':(0,0),'daily':(KB_IN,1),'demo-frozen':(KB_IN,0),'demo+daily':(KB_IN,1)}
for reason in (0,1000):
  print(f'--- reasoning tokens per call: {reason}')
  for m,(pin,pout) in models.items():
    L=J=0
    per_day=0
    for g in 'ab':
        l,j=game(g,0,0,pin,pout,reason); per_day+=l+j
    for g in 'cJ':
        for k,(ki,kl) in kbc.items():
            l,j=game(g,ki,kl,pin,pout,reason); per_day+=l+j
    daily=per_day*DAILY
    demo=0
    for g in 'cJ':
        l,j=game(g,KB_IN,1,pin,pout,reason); demo+=(l+j)*DEMO
    tot=daily+demo
    print(f'{m:32} per Daily Game (10 agents) ${per_day:.3f}  daily x{DAILY} ${daily:.2f}  demo {DEMO}x2 ${demo:.2f}  total ${tot:.2f}  x2 safety ${2*tot:.2f}')
jev_game=T*REGEN*JEV_TOK_TURN*JEV
print(f'Jev per J game ${jev_game:.5f}; Jev total ${jev_game*(4*DAILY+DEMO):.3f}')
