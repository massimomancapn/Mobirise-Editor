# encoding: utf-8
#---------------------------------------------------------------------------
# \file mobibeauty.py
# \brief
#
# \version rel. 1.0
# \date Created on 2025-07-22
# \author massimo
# Copyright (C) 2025 Massimo Manca - AIoTech All rights reserved.
#---------------------------------------------------------------------------

import json
import argparse
from pathlib import Path
import re
import sys

class MobiriseBeautifier:
    DEFAULT_INDENT = 2
    DEFAULT_HTML_INDENT = 4
    DEFAULT_MAX_LINE_LENGTH = 120
    DEFAULT_OUTPUT_SUFFIX = "_beautified"
    DEFAULT_INPUT_FILE = "project.mobirise"

    def __init__(self, indent=None, html_indent=None, max_html_line_length=None):
        self.indent = indent if indent is not None else self.DEFAULT_INDENT
        self.html_indent = html_indent if html_indent is not None else self.DEFAULT_HTML_INDENT
        self.max_html_line_length = max_html_line_length if max_html_line_length is not None else self.DEFAULT_MAX_LINE_LENGTH

    def _format_complex_attributes(self, tag):
        """Formatta attributi complessi come mbr-class e mbr-style"""
        # Gestione speciale per mbr-class e mbr-style
        for attr in ['mbr-class', 'mbr-style']:
            if attr in tag:
                # Estrae il valore dell'attributo
                match = re.search(f'{attr}="(.*?)"', tag)
                if match:
                    value = match.group(1)
                    # Formatta il contenuto JSON-like
                    formatted_value = value.replace(',', ',\n' + ' ' * (self.html_indent * 2))
                    tag = tag.replace(value, formatted_value)
        return tag

    def _split_long_attributes(self, tag):
        """Divide gli attributi lunghi su più righe"""
        if len(tag) <= self.max_html_line_length:
            return tag

        # Estrae tutti gli attributi
        attrs = re.findall(r'(\S+?=".*?")', tag)
        if not attrs or len(attrs) < 2:
            return tag

        # Ricostruisce il tag su più righe
        tag_name = tag.split(' ')[0]
        formatted_tag = [tag_name]
        
        for attr in attrs:
            if len('\n'.join(formatted_tag) + len(attr)) > self.max_html_line_length:
                formatted_tag.append('\n' + ' ' * self.html_indent + attr)
            else:
                formatted_tag.append(' ' + attr)
        
        return ''.join(formatted_tag)

    def _format_html(self, html_str):
        if not html_str.strip():
            return html_str

        # Processa i tag uno per uno
        lines = []
        current_tag = ''
        in_tag = False
        
        for char in html_str:
            if char == '<':
                if current_tag:
                    current_tag = self._format_complex_attributes(current_tag)
                    current_tag = self._split_long_attributes(current_tag)
                    lines.append(current_tag)
                current_tag = char
                in_tag = True
            elif char == '>':
                current_tag += char
                current_tag = self._format_complex_attributes(current_tag)
                current_tag = self._split_long_attributes(current_tag)
                lines.append(current_tag)
                current_tag = ''
                in_tag = False
            elif in_tag:
                current_tag += char
            else:
                if not current_tag and lines and not lines[-1].startswith('<'):
                    lines[-1] += char
                else:
                    current_tag += char

        if current_tag:
            lines.append(current_tag)

        # Applica l'indentazione
        formatted_lines = []
        current_indent = 0
        
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
                
            # Riduci l'indentazione per i tag di chiusura
            if stripped.startswith('</'):
                current_indent -= 1
                
            # Aggiungi la linea con l'indentazione corrente
            indent_str = ' ' * self.html_indent * current_indent
            formatted_lines.append(indent_str + stripped)
            
            # Aumenta l'indentazione per i tag di apertura
            if (stripped.startswith('<') and not stripped.startswith('</') 
                and '>' in stripped and not stripped.endswith('/>')
                and '</' not in stripped):
                current_indent += 1
        
        return '\n'.join(formatted_lines)

    def _process_dict(self, data, depth=0):
        processed = {}
        for key, value in data.items():
            if key == '_customHTML' and isinstance(value, str):
                processed[key] = self._format_html(value)
            elif isinstance(value, dict):
                processed[key] = self._process_dict(value, depth + 1)
            elif isinstance(value, list):
                processed[key] = [self._process_dict(item, depth + 1) if isinstance(item, dict) else item for item in value]
            else:
                processed[key] = value
        return processed

    def beautify_file(self, input_path=None, output_path=None, output_suffix=None):
        input_path = Path(input_path if input_path is not None else self.DEFAULT_INPUT_FILE)
        
        if not input_path.exists():
            raise FileNotFoundError(f"File di input non trovato: {input_path}")
            
        if output_path is None:
            suffix = output_suffix if output_suffix is not None else self.DEFAULT_OUTPUT_SUFFIX
            output_path = input_path.with_name(f"{input_path.stem}{suffix}{input_path.suffix}")
        else:
            output_path = Path(output_path)
        
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        processed_data = self._process_dict(data)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(processed_data, f, indent=self.indent, ensure_ascii=False)
        
        return output_path

def main():
    parser = argparse.ArgumentParser(description='Mobirise Project Beautifier')
    parser.add_argument('input', nargs='?', default=MobiriseBeautifier.DEFAULT_INPUT_FILE,
                       help=f'Percorso del file .mobirise da formattare (default: {MobiriseBeautifier.DEFAULT_INPUT_FILE})')
    parser.add_argument('-o', '--output', default=None, 
                       help='Percorso del file di output (default: usa il suffisso)')
    parser.add_argument('--indent', type=int, default=MobiriseBeautifier.DEFAULT_INDENT, 
                       help=f'Spazi per indentazione JSON (default: {MobiriseBeautifier.DEFAULT_INDENT})')
    parser.add_argument('--html-indent', type=int, default=MobiriseBeautifier.DEFAULT_HTML_INDENT, 
                       help=f'Spazi per indentazione HTML (default: {MobiriseBeautifier.DEFAULT_HTML_INDENT})')
    parser.add_argument('--max-line-length', type=int, default=MobiriseBeautifier.DEFAULT_MAX_LINE_LENGTH, 
                       help=f'Lunghezza massima riga HTML (default: {MobiriseBeautifier.DEFAULT_MAX_LINE_LENGTH})')
    parser.add_argument('--output-suffix', type=str, default=MobiriseBeautifier.DEFAULT_OUTPUT_SUFFIX,
                       help=f'Suffisso per il file di output (default: "{MobiriseBeautifier.DEFAULT_OUTPUT_SUFFIX}")')
    
    args = parser.parse_args()
    
    beautifier = MobiriseBeautifier(
        indent=args.indent,
        html_indent=args.html_indent,
        max_html_line_length=args.max_line_length
    )
    
    try:
        output_path = beautifier.beautify_file(
            args.input, 
            args.output, 
            args.output_suffix
        )
        print(f"File formattato creato con successo: {output_path}")
    except Exception as e:
        print(f"Errore durante la formattazione: {e}")

if __name__ == '__main__':
    # Fix per l'errore di PyDev
    if 'pydevd' in sys.modules:
        import pydevd
        if hasattr(pydevd, 'stoptrace'):
            pydevd.stoptrace()
    
    try:
        main()
    except Exception as e:
        print(f"Errore durante l'esecuzione: {e}")
        sys.exit(1)