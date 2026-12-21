import garden as G
B='/home/claude/build/garden/'
for g in(0,1,2,3):
    for s in G.SE: G.run('over',B+f'O{g}{s}',22,280,se=s,g=g)
