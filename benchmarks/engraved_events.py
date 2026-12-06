"""Read original engraved heads through Verovio when music21 cannot read a source."""

import re
from xml.etree import ElementTree as ET

import verovio
from smd import Event

XML_ID = '{http://www.w3.org/XML/1998/namespace}id'


def engraved_events(path, playback):
    verovio.enableLog(verovio.LOG_ERROR)
    engine = verovio.toolkit()
    engine.setOptions({'expandNever': not playback})
    if path.suffix == '.krn':
        # Humdrum explicitly enumerates measured tremolo attacks. Its visual flag
        # abbreviates these heads into one tremolo sign in Verovio's MEI export.
        source = path.read_text(encoding='utf-8')
        lines = []
        for row in source.splitlines():
            fields = row.split('\t')
            if row.startswith('*'):
                # An anonymous expansion names the intended repeat traversal.
                # Named alternatives (e.g. norep) can override it in Verovio.
                fields = ['*' if field in {'*tremolo', '*Xtremolo'} or
                          (playback and re.match(r'^\*>[^\[]+\[', field)) else field for field in fields]
            elif row and row[0] not in '!=':
                # Humdrum uses ':' for a rolled chord. Its heads share a printed
                # onset; MIDI rendering otherwise staggers them in time.
                fields = [field.replace(':', '') if ':' in field and re.search(r'\d[^ ]*[a-gA-G]', field)
                          else field for field in fields]
            lines.append('\t'.join(fields))
        loaded = engine.loadData('\n'.join(lines) + '\n')
    else:
        loaded = engine.loadFile(str(path))
    if not loaded:
        raise ValueError(f'Verovio could not read {path}')
    mei = ET.fromstring(engine.getMEI())
    parents = {child: node for node in mei.iter() for child in node}
    tied_in = {node.get('endid')[1:] for node in mei.findall('.//{*}tie[@endid]')}
    tied_out = {node.get('startid')[1:] for node in mei.findall('.//{*}tie[@startid]')}
    heads = {}
    for head in mei.findall('.//{*}note'):
        node = head
        staff, grace, triplet = 0, False, False
        while node is not None:
            if node.tag.endswith('}staff'):
                staff = int(node.get('n'))
                break
            grace = grace or bool(node.get('grace')) or node.tag.endswith('}graceGrp')
            triplet = triplet or (node.tag.endswith('}tuplet') and node.get('num') == '3' and node.get('numbase') == '2')
            node = parents.get(node)
        ident = head.get(XML_ID)
        if not grace and ident not in tied_in:
            heads[ident] = (staff, triplet, ident in tied_out)
    attacks, releases = {}, {}
    for position in engine.renderToTimemap():
        for key in position.get('on', []):
            attacks[key] = float(position['qstamp'])
        for key in position.get('off', []):
            releases[key] = float(position['qstamp'])
    events = []
    for key, onset in attacks.items():
        ident = engine.getNotatedIdForElement(key) if '-rend' in key else key
        if ident in heads:
            pitch = engine.getMIDIValuesForElement(key)['pitch']
            events.append(Event(onset, releases[key], pitch, *heads[ident]))
    first = min(event.onset for event in events)
    return sorted(event._replace(onset=event.onset - first, end=event.end - first) for event in events)
