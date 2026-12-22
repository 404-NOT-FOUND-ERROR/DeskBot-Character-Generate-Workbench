"""Collate unaltered prompts and the exact reference order of this experiment."""
from studio.common import *
def record():
    references=[
        ('第一张概念图','runs/dawn-01/concept-prompt.txt',['guides/hero.png','guides/S17.png'],'runs/dawn-01/concept.png'),
        ('四视图初稿 A','runs/dawn-01/sheet-prompt.txt',['guides/S17.png','runs/dawn-01/concept.png'],'runs/dawn-01/sheet.png'),
        ('重新约束侧面的四视图 B','runs/dawn-04/sheet-prompt.txt',['runs/dawn-01/sheet.png','guides/S17.png'],'runs/dawn-04/sheet.png')]
    sections=['# 曦绒 · 生图记录','以下三次使用内置 ImageGen。每次输入均按下列顺序引用。B 稿由本次开发者审图后提出侧面纠偏，沿用 A 的角色设计。提示词按英文原文存档。未在输出图上手绘工程结构。']
    for name,file,refs,out in references:
        sections+=['## '+name,' · '.join('[参考 '+str(i+1)+'](../'+v+')' for i,v in enumerate(refs))+' · [输出](../'+out+') · [提示词原件](../'+file+')','输出文件 `'+out+'`，SHA-256 `'+digest(ROOT/out)+'`','```text\n'+(ROOT/file).read_text(encoding='utf8').strip('\n')+'\n```']
    text='\n\n'.join(sections)+'\n'
    atomic(ROOT/'release/prompts.md',text)
    for _,file,_,_ in references:assert (ROOT/file).read_text(encoding='utf8').strip('\n') in text
if __name__=='__main__':record()
