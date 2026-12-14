"""Convert an embedding JSON report to a standalone SVG (no plotting dependency)."""
import argparse
import html
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('report',type=Path); p.add_argument('output',type=Path); a=p.parse_args()
    if a.report.resolve()==a.output.resolve(): p.error('Output must differ from input.')
    rows=json.loads(a.report.read_text(encoding='utf-8'))['pca_coordinates']
    if not rows: p.error('Report has no PCA coordinates.')
    xs=[r['x'] for r in rows]; ys=[r['y'] for r in rows]
    def scale(v,values,size): return (v-min(values))/(max(values)-min(values) or 1)*size
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="720" viewBox="0 0 1000 720">','<rect width="1000" height="720" fill="white"/>','<text x="45" y="38" font-family="sans-serif" font-size="22">PCA of word embeddings (exploratory)</text>','<rect x="55" y="65" width="890" height="590" fill="#f6f8fa" stroke="#94a3b8"/>','<text x="480" y="690" font-family="sans-serif">PC1</text><text x="10" y="350" font-family="sans-serif">PC2</text>']
    for r in rows:
        x=85+scale(r['x'],xs,820); y=625-scale(r['y'],ys,530); label=html.escape(r['word'])
        svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="#087f8c"><title>{label}</title></circle><text x="{x+5:.2f}" y="{y-6:.2f}" font-family="sans-serif" font-size="12">{label}</text>')
    svg.append('</svg>'); a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text('\n'.join(svg),encoding='utf-8')

if __name__=='__main__': main()
