"""Render the two unchanged reconstructions with the same cameras in the millimetre frame."""
from interface import *
def make(folder,arm,view='hero,front,left,back,right,quarter',res=976):
    d=Path(folder)/arm
    info=read(d/'fit.json')
    s=dict(title='原模 · '+arm,id='raw',still=True,objects=[
        dict(id='raw',name='混元原始外形',kind='head',group='head',npz='aligned.npz',colors=['#C9C9C2'])])
    dump(d/'scene.json',s)
    render(d,view,False,res,12)
if __name__=='__main__':
    for name in sys.argv[2:] or ['one','four']:make(sys.argv[1],name)
