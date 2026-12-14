#!/usr/bin/env python3
# encoding: utf-8
#---------------------------------------------------------------------------
# \file mobieditor.py
# \brief GUI Editor for Mobirise project files using Tkinter with gettext
# internationalization
#
# \version rel. 1.0
# \date Created on 2025-08-03
# \author massimo
# Copyright (C) 2025 Massimo Manca - AIoTech All rights reserved.
#---------------------------------------------------------------------------

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font
import gettext
import locale
import os
import json
import re
import logging
import sys
from pathlib import Path
from bs4 import BeautifulSoup

from pygments.lexers.data import JsonLexer
from pygments.lexers.html import HtmlLexer
from pygments.lexers.javascript import JavascriptLexer
from pygments.lexers.css import CssLexer
from pygments.token import Token, Keyword, Name, String, Comment, Number
import tempfile
import ctypes

# ----------------------- LOGGING SETUP ------------------------
def get_log_dir():
    app_name = "MobiriseEditor"

    if getattr(sys, 'frozen', False):
        # Frozen executable
        if sys.platform.startswith("win"):
            appdata = os.getenv('APPDATA')
            if appdata:
                return Path(appdata) / app_name
            else:
                return Path.home() / f".{app_name.lower()}"
        elif sys.platform == "darwin":
            # macOS
            return Path.home() / "Library" / "Application Support" / app_name
        else:
            # Linux or other Unix-like
            xdg_config_home = os.getenv('XDG_CONFIG_HOME')
            if xdg_config_home:
                return Path(xdg_config_home) / app_name
            else:
                return Path.home() / f".config" / app_name
    else:
        # Non-frozen, per sviluppo usa la cartella progetto o accanto allo script
        return Path(__file__).resolve().parent.parent / "log"

# Ora nel setup logging:

base_path = get_log_dir()
base_path.mkdir(parents=True, exist_ok=True)
exec_context = "[EXE]" if getattr(sys, 'frozen', False) else "[SCRIPT]"
log_file = base_path / "mobieditor.log"


logging.basicConfig(
    level=logging.DEBUG,
    format=f'{exec_context} %(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='a', encoding='utf-8'),  # Il file log, può fallire se non scrivibile
        logging.StreamHandler(sys.stdout)  # Handler per la console
    ]
)
logger = logging.getLogger(__name__)
# ---------------------------------------------------------------


def get_system_language():
    """
    Detects system language in a portable way (Windows, Linux, macOS).
    Returns the language code (e.g., 'it', 'en', 'fr').
    """
    try:
        lang, encoding = locale.getdefaultlocale()
        encoding = encoding
        if lang:
            language_code = lang.split('_')[0].lower()
            logger.debug(f"{exec_context} Detected language from getdefaultlocale: {language_code}")
            return language_code
    except (ValueError, TypeError):
        pass

    try:
        lang, encoding = locale.getlocale()
        encoding = encoding
        if lang:
            language_code = lang.split('_')[0].lower()
            logger.debug(f"{exec_context} Detected language from getlocale: {language_code}")
            return language_code
    except (ValueError, TypeError):
        pass

    try:
        for env_var in ['LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG']:
            lang = os.environ.get(env_var)
            if lang:
                language_code = lang.split('.')[0].split('_')[0].lower()
                if language_code:
                    logger.debug(f"{exec_context} Detected language from environment variable {env_var}: {language_code}")
                    return language_code
    except Exception:
        pass

    logger.debug(f"{exec_context} Using fallback language 'en'")
    return 'en'


def setup_i18n(script_path, domain='mobieditor', fallback_language='en'):
    """
    Configure gettext for internationalization.

    Args:
        script_path: Path of main script (usually __file__)
        domain: gettext domain name (name of .mo file without extension)
        fallback_language: fallback language code if system language not found

    Returns:
        the _ function for translations
    """
    script_path = script_path
    
    if getattr(sys, 'frozen', False):
        # Frozen: la cartella root è direttamente quella dell'exe
        project_root = Path(sys.executable).parent
        context = "[EXE]"
    else:
        # Esecuzione normale: lo script è in src/, la root è un livello sopra
        project_root = Path(__file__).resolve().parent.parent
        context = "[SCRIPT]"
    
    locales_dir = project_root / 'locales'

    system_lang = get_system_language()
    logger.info(f"{context} System language detected: {system_lang}")
    logger.info(f"{context} Locales directory: {locales_dir}")

    languages_to_try = [system_lang, fallback_language]
    translation = None
    used_language = fallback_language

    for lang in languages_to_try:
        try:
            mo_file = locales_dir / lang / 'LC_MESSAGES' / f'{domain}.mo'
            if mo_file.exists():
                logger.info(f"{context} Translation file found: {mo_file}")
                translation = gettext.translation(domain, localedir=str(locales_dir), languages=[lang], fallback=False)
                used_language = lang
                break
            else:
                logger.warning(f"{context} Translation file NOT found for {lang}: {mo_file}")
        except Exception as e:
            logger.error(f"{context} Error loading translation for {lang}: {e}")

    if translation is None:
        logger.warning(f"{context} Using fallback NullTranslations")
        translation = gettext.NullTranslations()

    translation.install()
    _ = translation.gettext

    logger.info(f"{context} i18n configured with language: {used_language}")
    return _



import configparser
from typing import List, Optional

class PrettyTextGenerator:
    def __init__(self, config_file_path: str = "html_keys_config.json", error_callback=None):
        """
        Inizializza il generator con le chiavi HTML da un file di configurazione.
        
        Args:
            config_file_path: Percorso al file di configurazione (JSON o INI)
            error_callback: Funzione da chiamare per gestire errori (es. messagebox per Tkinter)
        """
        self.default_keys = [
                'global_header_custom',
                'global_after_body',
                'global_footer_custom',
                'global_before_html',
                'meta_descr',
                'header_custom',
                'footer_custom', 
                'html_before',
                '_customHTML'
        ]
        self.error_callback = error_callback
        self.html_keys = self._load_html_keys_config(config_file_path)
    
    def _load_html_keys_config(self, config_file_path: str) -> List[str]:
        """
        Carica la lista delle chiavi HTML da un file di configurazione.
        Supporta formati JSON e INI.
        """
        if not os.path.exists(config_file_path):
            # Configurazione di default se il file non esiste
            self._create_default_config_file(config_file_path, self.default_keys)
            return self.default_keys.copy()
        
        file_extension = os.path.splitext(config_file_path)[1].lower()
        
        try:
            if file_extension == '.json':
                return self._load_json_config(config_file_path)
            elif file_extension in ['.ini', '.cfg']:
                return self._load_ini_config(config_file_path)
            else:
                raise ValueError(_("Unsupported file format: {file_extension}").format(file_extension=file_extension))        
        except Exception as e:
            error_msg = _("Configuration file download failed: {error}\nDefault configuration used.").format(error=str(e))            
            if self.error_callback:
                self.error_callback(error_msg)
            return self.default_keys.copy()
    
    def _load_json_config(self, config_file_path: str) -> List[str]:
        """Carica configurazione da file JSON."""
        with open(config_file_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            if isinstance(config, dict) and 'html_keys' in config:
                return config['html_keys']
            elif isinstance(config, list):
                return config
            else:
                raise ValueError(_("Not valid JSON format"))
    
    def _load_ini_config(self, config_file_path: str) -> List[str]:
        """Carica configurazione da file INI."""
        config = configparser.ConfigParser()
        config.read(config_file_path, encoding='utf-8')
        
        if 'HTML_KEYS' in config:
            # Modalità 1: lista separata da virgole
            if 'keys' in config['HTML_KEYS']:
                keys_str = config['HTML_KEYS']['keys']
                return [key.strip() for key in keys_str.split(',')]
            # Modalità 2: chiavi individuali con valori true/false
            else:
                return [key for key, value in config['HTML_KEYS'].items() 
                       if value.lower() in ['true', '1', 'yes', 'on']]
        else:
            raise ValueError(_("'HTML_KEYS' section not found in the INI file"))
    
    def _create_default_config_file(self, config_file_path: str, default_keys: List[str]):
        """Crea un file di configurazione di default."""
        try:
            file_extension = os.path.splitext(config_file_path)[1].lower()
            
            if file_extension == '.json':
                config = {
                    "html_keys": default_keys,
                    "_comment": "Lista delle chiavi che contengono codice HTML da formattare"
                }
                with open(config_file_path, 'w', encoding='utf-8') as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
            
            elif file_extension in ['.ini', '.cfg']:
                config = configparser.ConfigParser()
                config['HTML_KEYS'] = {}
                # Modalità lista separata da virgole
                config['HTML_KEYS']['keys'] = ', '.join(default_keys)
                
                with open(config_file_path, 'w', encoding='utf-8') as f:
                    f.write("# File di configurazione per le chiavi HTML\n")
                    f.write("# Le chiavi elencate qui saranno formattate come HTML\n\n")
                    config.write(f)
            
            if self.error_callback:
                self.error_callback(_("Default configuration file created: {config_file_path}").format(config_file_path=config_file_path))
        except Exception as e:
            if self.error_callback:
                self.error_callback(_("Impossible to create the configuration file: {e}").format(e = e))
    
    def reload_config(self, config_file_path: Optional[str] = None):
        """
        Ricarica la configurazione da file.
        
        Args:
            config_file_path: Nuovo percorso del file (opzionale)
        """
        if config_file_path:
            self.html_keys = self._load_html_keys_config(config_file_path)
        else:
            # Ricarica il file corrente
            self.html_keys = self._load_html_keys_config("html_keys_config.json")
    
    def add_html_key(self, key: str):
        """Aggiunge una chiave HTML alla lista corrente."""
        if key not in self.html_keys:
            self.html_keys.append(key)
    
    def remove_html_key(self, key: str):
        """Rimuove una chiave HTML dalla lista corrente."""
        if key in self.html_keys:
            self.html_keys.remove(key)
    
    def pretty_format_html(self, html_content: str) -> str:
        soup = BeautifulSoup(html_content, 'html.parser')
        html_pretty = soup.prettify()
        return html_pretty
    
    def generate_pretty_text(self, obj=None, indent_level=0):
        """
        Metodo principale per generare testo formattato.
        Ora supporta chiavi HTML configurabili.
        """
        if obj is None:
            obj = self.data  # Assumendo che sia un attributo della classe
        
        indent = " " * indent_level
        
        if isinstance(obj, dict):
            parts = ["{\n"]
            length = len(obj)
            for i, (k, v) in enumerate(obj.items()):
                escaped_key = k.replace('"', r'\"')
                parts.append(f'{indent}  "{escaped_key}": ')
                
                # Controlla se la chiave è nella lista delle chiavi HTML configurabili
                if k in self.html_keys and isinstance(v, str):
                    pretty_html = self.pretty_format_html(v)
                    indented_html = "\n".join("  " + line for line in pretty_html.splitlines())
                    parts.append('"""\n' + indented_html + f'\n{indent}  """')
                else:
                    if isinstance(v, (dict, list)):
                        parts.append(self.generate_pretty_text(v, indent_level + 1))
                    else:
                        parts.append(json.dumps(v, ensure_ascii=False))
                
                parts.append(",\n" if i < length - 1 else "\n")
            parts.append(indent + "}")
            return "".join(parts)
        
        elif isinstance(obj, list):
            parts = ["[\n"]
            length = len(obj)
            for i, item in enumerate(obj):
                parts.append(" " * (indent_level + 1) + self.generate_pretty_text(item, indent_level + 1))
                parts.append(",\n" if i < length - 1 else "\n")
            parts.append(indent + "]")
            return "".join(parts)
        
        else:
            return json.dumps(obj, ensure_ascii=False)












class MobiriseProjectEditor:
    def __init__(self, orig_filename='project.mobirise', error_callback=None):
        self.orig_filename = orig_filename
        self.data = None
        self.error_callback = error_callback
        self.generator = PrettyTextGenerator("html_keys_config.json", error_callback=error_callback)


    def load_original(self):
        logger.info(f"Loading original project file: {self.orig_filename}")
        with open(self.orig_filename, 'r', encoding='utf-8') as f:
            self.data = json.load(f)

    def load_from_data(self, data):
        self.data = data

    @staticmethod
    def pretty_format_html(html_str):
        soup = BeautifulSoup(html_str, 'html.parser')
        return soup.prettify()

    def generate_pretty_text(self, obj=None, indent_level=0):
        if obj is None:
            obj = self.data

        indent = "  " * indent_level

        if isinstance(obj, dict):
            parts = ["{\n"]
            length = len(obj)
            for i, (k, v) in enumerate(obj.items()):
                escaped_key = k.replace('"', r'\"')
                parts.append(f'{indent}  "{escaped_key}": ')

                if k == '_customHTML' and isinstance(v, str):
                    pretty_html = self.pretty_format_html(v)
                    indented_html = "\n".join("    " + line for line in pretty_html.splitlines())
                    parts.append('"""\n' + indented_html + f'\n{indent}  """')
                else:
                    if isinstance(v, (dict, list)):
                        parts.append(self.generate_pretty_text(v, indent_level + 1))
                    else:
                        parts.append(json.dumps(v, ensure_ascii=False))

                parts.append(",\n" if i < length - 1 else "\n")
            parts.append(indent + "}")
            return "".join(parts)

        elif isinstance(obj, list):
            parts = ["[\n"]
            length = len(obj)
            for i, item in enumerate(obj):
                parts.append("  " * (indent_level + 1) + self.generate_pretty_text(item, indent_level + 1))
                parts.append(",\n" if i < length - 1 else "\n")
            parts.append(indent + "]")
            return "".join(parts)

        else:
            return json.dumps(obj, ensure_ascii=False)

    @staticmethod
    def json_escape_html_string(s):
        return json.dumps(s)

    def fix_pretty_to_json(self, pretty_str):
        # Replace triple-quoted HTML parts with JSON-compatible escaped strings
        pattern = re.compile(r'"""\n(.*?)\n\s*"""', re.DOTALL)

        def replacer(match):
            html_content = match.group(1)
            unindented_lines = [line[4:] if line.startswith("    ") else line for line in html_content.splitlines()]
            unindented_html = "\n".join(unindented_lines)
            escaped = self.json_escape_html_string(unindented_html)
            return escaped

        fixed_str = pattern.sub(replacer, pretty_str)
        logger.debug(f"Fixed pretty JSON string for saving.")
        return fixed_str


class SyntaxHighlighter:
    def __init__(self, text_widget):
        self.text_widget = text_widget
        self.enabled = True
        self.pygments_tags = set()
        self.setup_tags()
        self._setup_pygments_token_map()

    def setup_tags(self):
        # JSON tags
        self.text_widget.tag_configure("json_key", foreground="#0066CC")
        self.text_widget.tag_configure("json_string", foreground="#008000")
        self.text_widget.tag_configure("json_number", foreground="#FF6600")
        self.text_widget.tag_configure("json_boolean", foreground="#0000FF")
        self.text_widget.tag_configure("json_null", foreground="#808080")
        self.text_widget.tag_configure("json_brace", foreground="#000000")
        self.text_widget.tag_configure("json_comment", foreground="#808080")

        # HTML tags
        self.text_widget.tag_configure("html_tag", foreground="#800080")
        self.text_widget.tag_configure("html_attribute", foreground="#FF0000")
        self.text_widget.tag_configure("html_string_text", foreground="#B22222")
        self.text_widget.tag_configure("html_value", foreground="#0000FF")
        self.text_widget.tag_configure("html_comment", foreground="#808080")

        # JavaScript tags
        self.text_widget.tag_configure("js_keyword", foreground="#0000FF")
        self.text_widget.tag_configure("js_string", foreground="#008000")
        self.text_widget.tag_configure("js_comment", foreground="#808080")
        self.text_widget.tag_configure("js_number", foreground="#FF6600")

        # CSS tags
        self.text_widget.tag_configure("css_selector", foreground="#800080")
        self.text_widget.tag_configure("css_property", foreground="#FF0000")
        self.text_widget.tag_configure("css_value", foreground="#0000FF")
        self.text_widget.tag_configure("css_comment", foreground="#808080")

    def _setup_pygments_token_map(self):
        self.token_map = {
            # JSON tokens
            Token.Tag: "json_key",
            Token.String.Double: "json_string",
            Token.String.Single: "json_string",
            Token.Number: "json_number",
            Token.Constant: "json_boolean",
            Token.Punctuation: "json_brace",
            Token.Comment: "json_comment",

            # HTML tokens
            Token.Attribute: "html_attribute",
            Token.Tag: "html_tag",
            Token.String.Double: "html_string_text",
            Token.String.Single: "html_string_text",
            Token.Comment: "html_comment",

            # JavaScript tokens
            Keyword: "js_keyword",
            Name: "js_keyword",
            String.Double: "js_string",
            String.Single: "js_string",
            Comment: "js_comment",
            Number: "js_number",

            # CSS tokens
            Token.Tag: "css_selector",
            Token.Attribute: "css_property",
            Token.String.Double: "css_value",
            Token.String.Single: "css_value",
            Token.Comment: "css_comment",
        }

    def clear_all_tags(self):
        all_tags = list(self.token_map.values())
        for tag in all_tags + list(self.pygments_tags):
            self.text_widget.tag_remove(tag, "1.0", tk.END)
        self.pygments_tags.clear()

    def apply_highlighting(self):
        if not self.enabled:
            return
        self.apply_highlighting_visible()

    def apply_highlighting_visible(self):
        if not self.enabled:
            return
        first_visible_idx = self.text_widget.index("@0,0")
        last_visible_idx = self.text_widget.index(f"@0,{self.text_widget.winfo_height()}")

        first_line = int(first_visible_idx.split('.')[0])
        last_line = int(last_visible_idx.split('.')[0])

        start_line = max(first_line - 25, 1)
        end_line = last_line + 25

        start_pos = f"{start_line}.0"
        end_pos = f"{end_line}.0"

        tags_to_remove = list(set(self.token_map.values()))
        for tag in tags_to_remove:
            self.text_widget.tag_remove(tag, start_pos, end_pos)
        self.pygments_tags.clear()

        content = self.text_widget.get(start_pos, end_pos)
        start_offset = self._pos_to_index(start_pos)
        self._highlight_json_recursive(content, start_offset)

    def _highlight_json_recursive(self, content, start_index):
        lexer = JsonLexer()
        tokens = list(lexer.get_tokens(content))
        pos_in_widget = start_index

        for token_type, token_value in tokens:
            length = len(token_value)
            tag_name = self._resolve_token_mapping(token_type, token_value)

            # Detect embedded HTML/JS/CSS strings and highlight inside
            if tag_name == "json_string":
                try:
                    str_content = json.loads(token_value)
                except Exception:
                    str_content = None

                lexer2 = None
                if str_content is not None and isinstance(str_content, str):
                    s = str_content.strip()
                    if s.startswith('<'):
                        lexer2 = HtmlLexer()
                    elif any(word in s for word in ("function", "var", "let", "const", ";")):
                        lexer2 = JavascriptLexer()
                    elif '{' in s and '}' in s and ':' in s:
                        lexer2 = CssLexer()

                if lexer2:
                    tk_start = self._char_to_tkinter_pos(content, pos_in_widget)
                    tk_end = self._char_to_tkinter_pos(content, pos_in_widget + length)
                    self.text_widget.tag_remove("json_string", tk_start, tk_end)
                    self._highlight_embedded_code(str_content, lexer2, pos_in_widget + 1)
                    pos_in_widget += length
                    continue

            if tag_name:
                tk_start = self._char_to_tkinter_pos(content, pos_in_widget)
                tk_end = self._char_to_tkinter_pos(content, pos_in_widget + length)
                self.text_widget.tag_add(tag_name, tk_start, tk_end)
                self.pygments_tags.add(tag_name)

            pos_in_widget += length

        return len(content)

    def _highlight_embedded_code(self, code_string, lexer, start_index):
        content = self.text_widget.get("1.0", tk.END).rstrip('\n')
        tokens = list(lexer.get_tokens(code_string))
        pos_in_code = 0
        pos_in_widget = start_index

        for token_type, token_value in tokens:
            length = len(token_value)
            tag_name = self._resolve_token_mapping(token_type, token_value)
            if tag_name:
                tk_start = self._char_to_tkinter_pos(content, pos_in_widget + pos_in_code)
                tk_end = self._char_to_tkinter_pos(content, pos_in_widget + pos_in_code + length)
                self.text_widget.tag_add(tag_name, tk_start, tk_end)
                self.pygments_tags.add(tag_name)
            pos_in_code += length

    def _resolve_token_mapping(self, token_type, token_value):
        token_value = token_value
        if token_type in self.token_map:
            return self.token_map[token_type]

        parts = str(token_type).split('.')
        while len(parts) > 1:
            parts = parts[:-1]
            try:
                parent_token = getattr(Token, '.'.join(parts))
                if parent_token in self.token_map:
                    return self.token_map[parent_token]
            except AttributeError:
                break
        return None

    def _char_to_tkinter_pos(self, content, char_index):
        if char_index > len(content):
            char_index = len(content)

        preceding_text = content[:char_index]
        line = preceding_text.count('\n') + 1
        if '\n' in preceding_text:
            col = len(preceding_text) - preceding_text.rfind('\n') - 1
        else:
            col = char_index
        return f"{line}.{col}"

    def _pos_to_index(self, pos):
        line, col = map(int, pos.split('.'))
        content = self.text_widget.get("1.0", tk.END)
        lines = content.split('\n')
        char_index = sum(len(lines[i]) + 1 for i in range(line - 1)) + col
        return char_index

    def toggle_highlighting(self, enabled):
        self.enabled = enabled
        if enabled:
            self.apply_highlighting_visible()
        else:
            self.clear_all_tags()


class FontDialog:
    def __init__(self, parent, current_font):
        self.parent = parent
        self.result = None
        self.current_font = current_font

        self.dialog = tk.Toplevel(parent)
        self.dialog.title(_("Select Font"))
        self.dialog.geometry("400x300")
        self.dialog.transient(parent)
        self.dialog.grab_set()

        self.setup_ui()

        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (self.dialog.winfo_width() // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")

    def setup_ui(self):
        main_frame = ttk.Frame(self.dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=_("Font:")).grid(row=0, column=0, sticky=tk.W, pady=2)
        self.font_var = tk.StringVar(value=self.current_font[0])
        font_combo = ttk.Combobox(main_frame, textvariable=self.font_var, width=30)
        font_combo['values'] = sorted(font.families())
        font_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=2, padx=(5, 0))

        ttk.Label(main_frame, text=_("Size:")).grid(row=1, column=0, sticky=tk.W, pady=2)
        self.size_var = tk.StringVar(value=str(self.current_font[1]))
        size_combo = ttk.Combobox(main_frame, textvariable=self.size_var, width=30)
        size_combo['values'] = [str(i) for i in range(8, 72)]
        size_combo.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=2, padx=(5, 0))

        ttk.Label(main_frame, text=_("Preview:")).grid(row=2, column=0, sticky=tk.W, pady=2)
        self.preview_text = tk.Text(main_frame, height=6, width=40)
        self.preview_text.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
        self.preview_text.insert("1.0", _('Sample text\n{\n  "key": "value",\n  "number": 123\n}'))

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=2, pady=10)

        ttk.Button(button_frame, text=_("OK"), command=self.ok_clicked).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text=_("Cancel"), command=self.cancel_clicked).pack(side=tk.LEFT, padx=2)

        font_combo.bind('<<ComboboxSelected>>', self.update_preview)
        size_combo.bind('<<ComboboxSelected>>', self.update_preview)
        font_combo.bind('<KeyRelease>', self.update_preview)
        size_combo.bind('<KeyRelease>', self.update_preview)

        main_frame.columnconfigure(1, weight=1)
        self.update_preview()

    def update_preview(self, event=None):
        event = event
        try:
            font_family = self.font_var.get()
            font_size = int(self.size_var.get())
            preview_font = (font_family, font_size)
            self.preview_text.configure(font=preview_font)
        except (ValueError, tk.TclError):
            pass

    def ok_clicked(self):
        try:
            font_family = self.font_var.get()
            font_size = int(self.size_var.get())
            self.result = (font_family, font_size)
            self.dialog.destroy()
        except ValueError:
            messagebox.showerror(_("Error"), _("Invalid font size"))

    def cancel_clicked(self):
        self.result = None
        self.dialog.destroy()


class FindReplaceDialog:
    def __init__(self, parent, text_widget):
        self.parent = parent
        self.text_widget = text_widget
        self.dialog = None
        self.find_var = tk.StringVar()
        self.replace_var = tk.StringVar()
        self.regex_var = tk.BooleanVar()
        self.case_var = tk.BooleanVar()
        self.last_search_pos = "1.0"

    def show(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return

        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title(_("Find and Replace"))

        parent_x = self.parent.winfo_x()
        parent_width = self.parent.winfo_width()
        dialog_width = 360

        parent_y = self.parent.winfo_y()
        xpos = parent_x + parent_width - dialog_width - 20
        ypos = parent_y + 20
        winpos = f"{dialog_width}x140+{xpos}+{ypos}"
        self.dialog.geometry(winpos)

        self.dialog.transient(self.parent)
        self.dialog.grab_set()

        main_frame = ttk.Frame(self.dialog, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        ttk.Label(main_frame, text=_("Find:")).grid(row=0, column=0, sticky=tk.W, pady=2)
        find_entry = ttk.Entry(main_frame, textvariable=self.find_var, width=40)
        find_entry.grid(row=0, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=2)
        find_entry.focus()

        ttk.Label(main_frame, text=_("Replace with:")).grid(row=1, column=0, sticky=tk.W, pady=2)
        replace_entry = ttk.Entry(main_frame, textvariable=self.replace_var, width=40)
        replace_entry.grid(row=1, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=2)

        options_frame = ttk.Frame(main_frame)
        options_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)

        ttk.Checkbutton(options_frame, text=_("Regex"), variable=self.regex_var).grid(row=0, column=0, sticky=tk.W)
        ttk.Checkbutton(options_frame, text=_("Case sensitive"), variable=self.case_var).grid(row=0, column=1, sticky=tk.W, padx=(20, 0))

        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.grid(row=3, column=0, columnspan=3, pady=10)

        ttk.Button(buttons_frame, text=_("Find"), command=self.find_next).grid(row=0, column=0, padx=2)
        ttk.Button(buttons_frame, text=_("Replace"), command=self.replace_current).grid(row=0, column=1, padx=2)
        ttk.Button(buttons_frame, text=_("Replace All"), command=self.replace_all).grid(row=0, column=2, padx=2)
        ttk.Button(buttons_frame, text=_("Close"), command=self.close).grid(row=0, column=3, padx=2)

        main_frame.columnconfigure(1, weight=1)

        find_entry.bind('<Return>', lambda e: self.find_next())
        replace_entry.bind('<Return>', lambda e: self.find_next())

    def find_next(self):
        pattern = self.find_var.get()
        if not pattern:
            return

        flags = 0 if self.case_var.get() else re.IGNORECASE

        try:
            if self.regex_var.get():
                content = self.text_widget.get("1.0", tk.END)
                start_idx = self.text_widget.index(self.last_search_pos)
                line, col = map(int, start_idx.split('.'))

                lines = content.split('\n')
                char_pos = sum(len(lines[i]) + 1 for i in range(line - 1)) + col

                match = re.search(pattern, content[char_pos:], flags)
                if match:
                    abs_start = char_pos + match.start()
                    abs_end = char_pos + match.end()

                    char_count = 0
                    for line_num, line in enumerate(lines):
                        if char_count + len(line) >= abs_start:
                            start_col = abs_start - char_count
                            start_pos = f"{line_num + 1}.{start_col}"
                            break
                        char_count += len(line) + 1

                    char_count = 0
                    for line_num, line in enumerate(lines):
                        if char_count + len(line) >= abs_end:
                            end_col = abs_end - char_count
                            end_pos = f"{line_num + 1}.{end_col}"
                            break
                        char_count += len(line) + 1

                    self.text_widget.tag_remove(tk.SEL, "1.0", tk.END)
                    self.text_widget.tag_add(tk.SEL, start_pos, end_pos)
                    self.text_widget.mark_set(tk.INSERT, end_pos)
                    self.text_widget.see(start_pos)
                    self.last_search_pos = end_pos
                else:
                    self.last_search_pos = "1.0"
                    messagebox.showinfo(_("Search"), _("End of document reached"))
            else:
                pos = self.text_widget.search(pattern, self.last_search_pos, tk.END, nocase=not self.case_var.get())
                if pos:
                    end_pos = f"{pos}+{len(pattern)}c"
                    self.text_widget.tag_remove(tk.SEL, "1.0", tk.END)
                    self.text_widget.tag_add(tk.SEL, pos, end_pos)
                    self.text_widget.mark_set(tk.INSERT, end_pos)
                    self.text_widget.see(pos)
                    self.last_search_pos = end_pos
                else:
                    self.last_search_pos = "1.0"
                    messagebox.showinfo(_("Search"), _("End of document reached"))
        except re.error as e:
            messagebox.showerror(_("Regex Error"), _("Invalid regular expression: {err}").format(err=str(e)))

    def replace_current(self):
        if self.text_widget.tag_ranges(tk.SEL):
            replacement = self.replace_var.get()
            self.text_widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
            self.text_widget.insert(tk.INSERT, replacement)
            self.find_next()

    def replace_all(self):
        pattern = self.find_var.get()
        replacement = self.replace_var.get()
        if not pattern:
            return

        content = self.text_widget.get("1.0", tk.END)
        flags = 0 if self.case_var.get() else re.IGNORECASE

        try:
            if self.regex_var.get():
                new_content, count = re.subn(pattern, replacement, content, flags=flags)
            else:
                if self.case_var.get():
                    new_content = content.replace(pattern, replacement)
                    count = content.count(pattern)
                else:
                    new_content, count = re.subn(re.escape(pattern), replacement, content, flags=flags)

            self.text_widget.delete("1.0", tk.END)
            self.text_widget.insert("1.0", new_content)
            messagebox.showinfo(_("Replace All"), _("Replaced {count} occurrences").format(count=count))
        except re.error as e:
            messagebox.showerror(_("Regex Error"), _("Invalid regular expression: {err}").format(err=str(e)))

    def close(self):
        if self.dialog:
            self.dialog.destroy()


class MobiriseEditorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title(_("Mobirise Project Editor"))
        self.root.geometry("1000x700")
        
        # Imposta WM_CLASS correttamente (nome dell'applicazione)
        self.root.tk.call('wm', 'command', self.root._w, '/usr/bin/mobieditor')       
        # Imposta anche il nome della classe (opzionale ma consigliato)
        self.root.tk.call('set', '::tk::appname', 'Mobieditor')        
        # Imposta l'icona della finestra
        self.set_window_icon()
        
        self.editor = MobiriseProjectEditor(error_callback=self.show_error)
        self.current_file = None
        self.is_modified = False
        self.current_font = ('Consolas', 10)
        self.syntax_enabled = True

        self.setup_ui()
        self.setup_menu()
        
        self.highlighter = SyntaxHighlighter(self.text_area)

        self.text_area.bind('<KeyPress>', self.on_text_modified)
        self.text_area.bind('<Button-1>', self.on_text_modified)
        self.text_area.bind('<KeyRelease>', self.on_text_changed)
        self.text_area.bind("<MouseWheel>", self.on_scroll_event)
        self.text_area.bind("<Button-4>", self.on_scroll_event)
        self.text_area.bind("<Button-5>", self.on_scroll_event)

        self.v_scrollbar.configure(command=self.on_v_scroll)
        self.h_scrollbar.configure(command=self.on_h_scroll)

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_ui(self):
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        toolbar = ttk.Frame(main_frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(toolbar, text=_("Open"), command=self.open_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text=_("Save"), command=self.save_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text=_("Save As..."), command=self.save_as_file).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient='vertical').pack(side=tk.LEFT, fill='y', padx=5)
        ttk.Button(toolbar, text=_("Find/Replace"), command=self.show_find_replace).pack(side=tk.LEFT, padx=2)

        text_frame = ttk.Frame(main_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.text_area = tk.Text(text_frame, wrap=tk.NONE, font=self.current_font, undo=True)

        self.v_scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.text_area.yview)
        self.h_scrollbar = ttk.Scrollbar(text_frame, orient=tk.HORIZONTAL, command=self.text_area.xview)

        self.text_area.configure(yscrollcommand=self.v_scrollbar.set, xscrollcommand=self.h_scrollbar.set)

        self.text_area.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))

        text_frame.grid_rowconfigure(0, weight=1)
        text_frame.grid_columnconfigure(0, weight=1)

        self.status_var = tk.StringVar()
        self.status_var.set(_("Ready"))
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(fill=tk.X, pady=(5, 0))

        self.find_replace = FindReplaceDialog(self.root, self.text_area)

    def setup_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=_("File"), menu=file_menu)
        file_menu.add_command(label=_("Open..."), command=self.open_file, accelerator="Ctrl+O")
        file_menu.add_separator()
        file_menu.add_command(label=_("Save"), command=self.save_file, accelerator="Ctrl+S")
        file_menu.add_command(label=_("Save As..."), command=self.save_as_file, accelerator="Ctrl+Shift+S")
        file_menu.add_separator()
        file_menu.add_command(label=_("Exit"), command=self.on_closing)

        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=_("View"), menu=view_menu)
        view_menu.add_command(label=_("Font..."), command=self.show_font_dialog)
        view_menu.add_separator()
        self.syntax_var = tk.BooleanVar(value=self.syntax_enabled)
        view_menu.add_checkbutton(label=_("Syntax Highlighting"), variable=self.syntax_var, command=self.toggle_syntax_highlighting)

        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=_("Edit"), menu=edit_menu)
        edit_menu.add_command(label=_("Undo"), command=lambda: self.text_area.edit_undo(), accelerator="Ctrl+Z")
        edit_menu.add_command(label=_("Redo"), command=lambda: self.text_area.edit_redo(), accelerator="Ctrl+Y")
        edit_menu.add_separator()
        edit_menu.add_command(label=_("Cut"), command=lambda: self.text_area.event_generate("<<Cut>>"), accelerator="Ctrl+X")
        edit_menu.add_command(label=_("Copy"), command=lambda: self.text_area.event_generate("<<Copy>>"), accelerator="Ctrl+C")
        edit_menu.add_command(label=_("Paste"), command=lambda: self.text_area.event_generate("<<Paste>>"), accelerator="Ctrl+V")
        edit_menu.add_separator()
        edit_menu.add_command(label=_("Find/Replace..."), command=self.show_find_replace, accelerator="Ctrl+F")

        self.root.bind('<Control-o>', lambda e: self.open_file())
        self.root.bind('<Control-s>', lambda e: self.save_file())
        self.root.bind('<Control-Shift-S>', lambda e: self.save_as_file())
        self.root.bind('<Control-f>', lambda e: self.show_find_replace())

    def set_window_icon(self):
        """Gestione icona compatibile con Windows/Linux/Mac, per script ed eseguibili"""
        icon_loaded = False
        
        # 1. Determina i percorsi base
        if getattr(sys, 'frozen', False):
            # Modalità eseguibile (cx_Freeze/pyinstaller)
            base_path = os.path.dirname(sys.executable)
            res_path = getattr(sys, '_MEIPASS', base_path)  # Supporto pyinstaller
        else:
            # Modalità script
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            res_path = os.path.join(base_path, 'res')
    
        # 2. Ricerca percorsi icona
        icon_paths = []
        if sys.platform == 'win32':
            icon_paths = [
                os.path.join(res_path, 'mobieditor.ico'),
                os.path.join(base_path, 'mobieditor.ico'),
                os.path.join(res_path, 'icons', 'win', 'mobieditor.ico')
            ]
        else:  # Linux/Mac
            icon_paths = [
                os.path.join(res_path, 'mobieditor.png'),
                os.path.join(base_path, 'mobieditor.png'),
                os.path.join(res_path, 'icons', '128x128', 'apps', 'mobieditor.png'),
                '/usr/share/icons/hicolor/128x128/apps/mobieditor.png'
            ]
    
        # 3. Tentativo di caricamento
        for path in icon_paths:
            if os.path.exists(path):
                try:
                    if sys.platform == 'win32':
                        self.root.iconbitmap(path)
                        # Windows AppUserModelID (opzionale ma utile)
                        if hasattr(ctypes, 'windll'):
                            try:
                                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('aiotech.mobieditor.1.0')
                            except:
                                pass
                    else:
                        img = tk.PhotoImage(file=path)
                        self.root.tk.call('wm', 'iconphoto', self.root._w, img)
                    
                    logger.info(f"Icon loaded from: {path}")
                    icon_loaded = True
                    break
                except Exception as e:
                    logger.warning(f"Could not load icon from {path}: {e}")
    
        # 4. Fallback per Windows executables (senza win32api)
        if not icon_loaded and sys.platform == 'win32' and getattr(sys, 'frozen', False):
            try:
                temp_icon = os.path.join(tempfile.gettempdir(), 'mobieditor_temp.ico')
                with open(temp_icon, 'wb') as f:
                    # Estrai la prima icona dall'exe (semplificato)
                    with open(sys.executable, 'rb') as exe:
                        exe.seek(0)
                        data = exe.read()
                        icon_offset = data.find(b'\x00\x00\x01\x00')  # Header .ico
                        if icon_offset != -1:
                            f.write(data[icon_offset:icon_offset+100000])  # Dimensione approssimativa
                            self.root.iconbitmap(temp_icon)
                            logger.info("Used embedded executable icon")
            except Exception as e:
                logger.error(f"Fallback icon extraction failed: {e}")
            
            
    def set_window_icon_2(self):
        """Gestione icona cross-platform per tutte le situazioni"""
        icon_paths = []
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if not getattr(sys, 'frozen', False) else os.path.dirname(sys.executable)
        
        # Configurazione specifica per piattaforma
        if sys.platform == 'win32':
            icon_paths = [
                os.path.join(base_path, 'mobieditor.ico'),
                os.path.join(base_path, 'res', 'icons', 'win', 'mobieditor.ico'),
                os.path.join(base_path, 'res', 'icons', 'mobieditor.ico')  # Fallback
            ]
        elif sys.platform == 'darwin':  # macOS
            icon_paths = [
                os.path.join(base_path, 'res', 'icons', 'mac', 'mobieditor.icns'),
                os.path.join(base_path, 'mobieditor.icns')
            ]
        else:  # Linux e altri
            icon_paths = [
                os.path.join(base_path, 'res', 'icons', '128x128', 'apps', 'mobieditor.png'),
                os.path.join(base_path, 'res', 'icons', '64x64', 'apps', 'mobieditor.png'),
                '/usr/share/icons/hicolor/128x128/apps/mobieditor.png',
                '/usr/share/pixmaps/mobieditor.png'
            ]
    
        # Tentativo di caricamento icona
        for path in icon_paths:
            if os.path.exists(path):
                try:
                    if sys.platform == 'win32':
                        self.root.iconbitmap(path)
                        # Imposta AppUserModelID per la taskbar di Windows
                        if hasattr(ctypes, 'windll'):
                            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('aiotech.mobieditor.1.0')
                    elif sys.platform == 'darwin':
                        # macOS richiede un approccio specifico (pyobjc)
                        try:
                            from AppKit import NSImage, NSApplication, NSApplicationActivationPolicyRegular
                            app = NSApplication.sharedApplication()
                            img = NSImage.alloc().initWithContentsOfFile_(path)
                            app.setApplicationIconImage_(img)
                            app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
                        except ImportError:
                            logger.warning("PyObjC non disponibile, icona macOS non impostata")
                    else:  # Linux
                        img = tk.PhotoImage(file=path)
                        self.root.tk.call('wm', 'iconphoto', self.root._w, img)
                    
                    logger.info(f"Icon loaded from: {path}")
                    break
                except Exception as e:
                    logger.warning(f"Could not load icon from {path}: {e}")
        else:
            logger.warning("No valid icon found in any of the searched paths")
    
    
    
    def set_window_icon_old2(self):
        """Cerca e imposta l'icona della finestra nei percorsi corretti"""
        # 1. Prima cerca nei percorsi locali del progetto
        project_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        local_icon_paths = [
            os.path.join(project_base, 'res', 'icons', '128x128', 'apps', 'mobieditor.png'),
            os.path.join(project_base, 'res', 'icons', '64x64', 'apps', 'mobieditor.png'),
            os.path.join(project_base, 'res', 'icons', '48x48', 'apps', 'mobieditor.png'),
            os.path.join(project_base, 'res', 'icons', 'scalable', 'apps', 'mobieditor.svg'),
            os.path.join(project_base, 'mobieditor.png')  # Icona nella root del progetto
        ]
        
        # 2. Poi nei percorsi di sistema (come fallback)
        system_icon_paths = [
            '/usr/share/icons/hicolor/128x128/apps/mobieditor.png',
            '/usr/share/icons/hicolor/64x64/apps/mobieditor.png',
            '/usr/share/icons/hicolor/48x48/apps/mobieditor.png',
            '/usr/share/pixmaps/mobieditor.png'
        ]
        
        # Combina i percorsi con priorità ai locali
        icon_paths = local_icon_paths + system_icon_paths
        
        for path in icon_paths:
            if os.path.exists(path):
                try:
                    if path.endswith('.svg'):
                        # Converti SVG in PNG temporaneo (richiede cairosvg)
                        try:
                            import cairosvg
                            temp_png = os.path.join(tempfile.gettempdir(), 'mobieditor_temp.png')
                            cairosvg.svg2png(url=path, write_to=temp_png)
                            img = tk.PhotoImage(file=temp_png)
                            self.root.iconphoto(True, img)
                            logger.info(f"SVG icon converted and loaded from: {path}")
                        except ImportError:
                            logger.warning("cairosvg not available, skipping SVG icon")
                            continue
                    else:
                        # Per PNG e altri formati
                        img = tk.PhotoImage(file=path)
                        self.root.iconphoto(True, img)
                        logger.info(f"Icon loaded from: {path}")
                    break
                except Exception as e:
                    logger.warning(f"Could not load icon from {path}: {e}")
                    continue
        else:
            logger.warning("No valid icon found in any of the searched paths")
    
    def set_window_icon_old(self):
        """Cerca e imposta l'icona della finestra se disponibile"""
        icon_paths = [
            '/usr/share/icons/hicolor/128x128/apps/mobieditor.png',
            '/usr/share/icons/hicolor/64x64/apps/mobieditor.png',
            '/usr/share/icons/hicolor/48x48/apps/mobieditor.png',
            '/usr/share/pixmaps/mobieditor.png',
            os.path.join(os.path.dirname(__file__), 'mobieditor.png')
        ]
        
        for path in icon_paths:
            if os.path.exists(path):
                try:
                    img = tk.PhotoImage(file=path)
                    self.root.tk.call('wm', 'iconphoto', self.root._w, img)
                    logger.info(f"Icon loaded from: {path}")
                    break
                except Exception as e:
                    logger.warning(f"Could not load icon from {path}: {e}")
            else:
                logger.warning(f"{path}: does not exist!")

    def show_error(self, message):
        messagebox.showerror(_("Configuration Error"), message)

    def on_scroll_event(self, event):
        event = event
        if self.syntax_enabled:
            self.root.after_idle(self.highlighter.apply_highlighting_visible)
        return None

    def on_v_scroll(self, *args):
        self.text_area.yview(*args)
        if self.syntax_enabled:
            self.root.after_idle(self.highlighter.apply_highlighting_visible)

    def on_h_scroll(self, *args):
        self.text_area.xview(*args)

    def on_text_modified(self, event=None):
        event = event
        if not self.is_modified:
            self.is_modified = True
            self.update_title()

    def on_text_changed(self, event=None):
        event = event
        if self.syntax_enabled:
            self.root.after_idle(self.highlighter.apply_highlighting_visible)

    def update_title(self):
        title = _("Mobirise Project Editor")
        if self.current_file:
            title += f" - {os.path.basename(self.current_file)}"
        if self.is_modified:
            title += " *"
        self.root.title(title)

    def open_file(self):
        if self.is_modified and not self.ask_save_changes():
            return

        filetypes = [
            (_("Mobirise files"), "*.mobirise"),
            (_("JSON files"), "*.json"),
            (_("All files"), "*.*")
        ]

        filename = filedialog.askopenfilename(
            title=_("Open Mobirise/JSON File"),
            filetypes=filetypes
        )

        if filename:
            try:
                self.editor.orig_filename = filename
                self.editor.load_original()

                pretty_text = self.editor.generator.generate_pretty_text()

                self.text_area.delete("1.0", tk.END)
                self.text_area.insert("1.0", pretty_text)

                self.current_file = filename
                self.is_modified = False
                self.update_title()
                self.status_var.set(_("File loaded: {name}").format(name=os.path.basename(filename)))
                logger.info(f"{exec_context} File loaded: {filename}")

                if self.syntax_enabled:
                    self.root.after_idle(self.highlighter.apply_highlighting_visible)

            except Exception as e:
                logger.error(f"{exec_context} Error opening file {filename}: {e}")
                messagebox.showerror(_("Error"), _("Cannot open file:\n{err}").format(err=str(e)))

    def save_file(self):
        if not self.current_file:
            self.save_as_file()
            return

        base, ext = os.path.splitext(self.current_file)
        output_file = f"{base}_edited{ext}"
        self.save_to_file(output_file)

    def save_as_file(self):
        if not self.current_file:
            messagebox.showwarning(_("Warning"), _("No file opened"))
            return

        base, ext = os.path.splitext(self.current_file)
        default_name = f"{os.path.basename(base)}_edited{ext}"

        filetypes = [
            (_("JSON files"), "*.json"),
            (_("Mobirise files"), "*.mobirise"),
            (_("All files"), "*.*")
        ]

        filename = filedialog.asksaveasfilename(
            title=_("Save file as..."),
            defaultextension=".json",
            filetypes=filetypes,
            initialfile=default_name
        )

        if filename:
            self.save_to_file(filename)

    def save_to_file(self, filename):
        try:
            pretty_content = self.text_area.get("1.0", tk.END)
            json_content = self.editor.fix_pretty_to_json(pretty_content)
            json_obj = json.loads(json_content)

            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(json_obj, f, indent=4, ensure_ascii=False)

            self.is_modified = False
            self.update_title()
            self.status_var.set(_("File saved: {name}").format(name=os.path.basename(filename)))
            logger.info(f"{exec_context} File saved: {filename}")
            messagebox.showinfo(_("Success"), _("File saved as:\n{filename}").format(filename=filename))
        except json.JSONDecodeError as e:
            logger.error(f"{exec_context} JSON decode error saving file {filename}: {e}")
            messagebox.showerror(_("JSON Error"), _("Content is not valid JSON:\n{err}").format(err=str(e)))
        except Exception as e:
            logger.error(f"{exec_context} Error saving file {filename}: {e}")
            messagebox.showerror(_("Error"), _("Cannot save file:\n{err}").format(err=str(e)))

    def show_font_dialog(self):
        dialog = FontDialog(self.root, self.current_font)
        self.root.wait_window(dialog.dialog)

        if dialog.result:
            self.current_font = dialog.result
            self.text_area.configure(font=self.current_font)
            if self.syntax_enabled:
                self.highlighter.setup_tags()
                self.root.after_idle(self.highlighter.apply_highlighting_visible)
            logger.info(f"{exec_context} Font changed to: {self.current_font}")

    def toggle_syntax_highlighting(self):
        self.syntax_enabled = self.syntax_var.get()
        self.highlighter.toggle_highlighting(self.syntax_enabled)
        logger.info(f"{exec_context} Syntax highlighting toggled: {self.syntax_enabled}")

    def show_find_replace(self):
        self.find_replace.show()
        logger.info(f"{exec_context} Find/Replace dialog opened")

    def ask_save_changes(self):
        if not self.is_modified:
            return True

        result = messagebox.askyesnocancel(
            _("Unsaved Changes"),
            _("The file contains unsaved changes. Do you want to save before continuing?")
        )

        if result is True:
            self.save_file()
            return not self.is_modified
        elif result is False:
            return True
        else:
            return False

    def on_closing(self):
        if self.ask_save_changes():
            logger.info(f"{exec_context} Application closed by user.")
            self.root.destroy()


def main():
    global _
    _ = setup_i18n(__file__)
    logger.info(f"{exec_context} Application started")

    root = tk.Tk()
    app = MobiriseEditorGUI(root)
    app = app

    root.mainloop()
    logger.info(f"{exec_context} Application exited")


if __name__ == '__main__':
    main()
