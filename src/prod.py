import garden as G,sys,os
B='/home/claude/build/garden/'
for g in(0,1,2,3): G.run('ground',B+f'G{g}',22,280,g=g)
G.SNOW=1; G.run('ground',B+'GS',22,280,g=2); G.SNOW=0
