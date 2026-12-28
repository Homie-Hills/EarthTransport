from pathlib import Path
root=Path(__file__).resolve().parent
page=(root/'map.template.html').read_text(encoding='utf8')
for tag,key in [('__DATA__','latvia'),('__BORDER__','border')]:
 page=page.replace(tag,(root/'data'/f'{key}.json').read_text(encoding='utf8').replace('<',r'\u003c'))
(root/'Latvia.html').write_text(page,encoding='utf8')
