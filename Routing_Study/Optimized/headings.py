"""Generate a synthetic two-way SUMO velocity overlay for the fixed graph."""
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree as ET
import csv

HERE = Path(__file__).resolve().parent


def create():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d/'n.xml').write_text('<nodes><node id="a" x="0" y="0"/><node id="b" x="2400" y="0"/></nodes>')
        (d/'e.xml').write_text('<edges><edge id="east" from="a" to="b" speed="25"/>'
                               '<edge id="west" from="b" to="a" speed="25"/></edges>')
        subprocess.run(['netconvert','-n','n.xml','-e','e.xml','-o','net.xml'],cwd=d,check=True)
        lines = ['<routes><route id="east" edges="east"/><route id="west" edges="west"/>']
        for k in range(100):
            way = 'east' if k%2 else 'west'
            lines.append(f'<vehicle id="V{k+1}" route="{way}" depart="0" departPos="{1300-22*(k//2)}" departSpeed="10"/>')
        (d/'r.xml').write_text(''.join(lines)+'</routes>')
        subprocess.run(['sumo','-n','net.xml','-r','r.xml','--end','5','--seed','2027',
                        '--fcd-output','trace.xml','--no-step-log'],cwd=d,check=True)
        frames = ET.parse(d/'trace.xml').getroot()
        assert len(frames)==5 and all(len(frame)==100 for frame in frames)
        with (HERE/'headings.csv').open('w',newline='') as f:
            out = csv.writer(f)
            out.writerow(['second','node','x','speed','angle'])
            for frame in frames:
                for vehicle in frame:
                    out.writerow([frame.get('time')]+[vehicle.get(k) for k in ('id','x','speed','angle')])


if __name__=='__main__':
    create()
