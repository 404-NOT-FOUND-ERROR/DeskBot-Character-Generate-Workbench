from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import *
def export():
    out=['# 听雨 · 一张概念图与四轮制图','',
      '使用内置 ImageGen。保留原始图片、提示语、参考顺序与输出摘要。原始概念由愿望和 S17 比例参考生成。A 与 B 的提示包含人工指导。C 和 D 逐字使用了前一轮预检导出的修图建议，仍由人调用图像工具和选定提交版本。未用画笔重画输入。只有 D 进入混元。','']
    g='guides/S17.png'
    d='jobs/rain-01/'
    for label,base,art,prompt,ref in [
            ('概念稿',d,'concept.png','concept-prompt.txt','guides/hero.png'),
            ('A · 首次四视图',d+'round-A/','sheet.png','sheet-prompt.txt',d+'concept.png'),
            ('B · 纠正玻璃尺寸和侧向',d+'round-B/','sheet.png','sheet-prompt.txt',d+'round-A/sheet.png'),
            ('C · 自动建议修订第一轮',d+'round-C/','sheet.png','sheet-prompt.txt',d+'round-B/sheet.png'),
            ('D · 自动建议修订第二轮',d,'sheet.png','sheet-prompt.txt',d+'round-C/sheet.png')]:
        source=ROOT/base/prompt
        if label.startswith(('C','D')):
            assert digest(source)==digest((ROOT/ref).parent/'precheck/revision-brief.txt')
        out.extend(['## '+label,'',f'[参考 1](../{ref}) · [参考 2](../{g}) · [图像输出](../{base}{art}) · [提示原文](../{base}{prompt})','',
             '输出文件 '+chr(96)+base+art+chr(96)+'，SHA-256 '+chr(96)+digest(ROOT/base/art)+chr(96),'',
             chr(96)*3+'text',source.read_text(encoding='utf-8-sig').rstrip(),chr(96)*3,''])
    atomic(ROOT/'release/rain-prompts.md','\n'.join(out))
if __name__=='__main__':export()
