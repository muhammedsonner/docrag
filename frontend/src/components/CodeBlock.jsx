import { useMemo, useState } from 'react'
import { Check, Code2, Copy, WrapText } from 'lucide-react'

const LANG_LABELS = {
  js: 'JavaScript',
  javascript: 'JavaScript',
  jsx: 'JSX',
  ts: 'TypeScript',
  typescript: 'TypeScript',
  tsx: 'TSX',
  py: 'Python',
  python: 'Python',
  rs: 'Rust',
  rust: 'Rust',
  sql: 'SQL',
  sh: 'Bash',
  bash: 'Bash',
  shell: 'Shell',
  powershell: 'PowerShell',
  ps1: 'PowerShell',
  json: 'JSON',
  yaml: 'YAML',
  yml: 'YAML',
  html: 'HTML',
  css: 'CSS',
  c: 'C',
  cpp: 'C++',
  cs: 'C#',
  java: 'Java',
  go: 'Go',
  md: 'Markdown',
  markdown: 'Markdown',
  text: 'Metin',
  plaintext: 'Metin',
}

const KEYWORDS = new Set([
  'async', 'await', 'break', 'case', 'catch', 'class', 'const', 'continue',
  'def', 'default', 'del', 'do', 'elif', 'else', 'enum', 'export', 'extends',
  'false', 'False', 'finally', 'fn', 'for', 'from', 'function', 'if', 'impl',
  'import', 'in', 'interface', 'is', 'lambda', 'let', 'loop', 'match', 'mod',
  'mut', 'new', 'nil', 'None', 'not', 'null', 'or', 'and', 'pass', 'pub',
  'raise', 'ref', 'return', 'self', 'Self', 'static', 'struct', 'super',
  'switch', 'this', 'throw', 'trait', 'true', 'True', 'try', 'type', 'typeof',
  'undefined', 'use', 'var', 'void', 'where', 'while', 'with', 'yield',
  'SELECT', 'FROM', 'WHERE', 'INSERT', 'INTO', 'VALUES', 'UPDATE', 'SET',
  'DELETE', 'CREATE', 'TABLE', 'INDEX', 'JOIN', 'LEFT', 'RIGHT', 'INNER',
  'OUTER', 'ON', 'AS', 'ORDER', 'BY', 'GROUP', 'LIMIT', 'RETURNING', 'AND',
  'OR', 'NOT', 'NULL', 'PRIMARY', 'KEY', 'REFERENCES', 'CASCADE', 'DEFAULT',
  'WITH', 'CASE', 'WHEN', 'THEN', 'END',
])

const TOKEN_REGEX =
  /(\/\/[^\n]*|#\[[^\]]*\]|#[^\n]*|--[^\n]*|\/\*[\s\S]*?\*\/|"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g

function highlightCode(code) {
  const tokens = []
  let lastIndex = 0
  let match

  TOKEN_REGEX.lastIndex = 0
  while ((match = TOKEN_REGEX.exec(code)) !== null) {
    if (match.index > lastIndex) {
      tokens.push({ type: 'plain', value: code.slice(lastIndex, match.index) })
    }

    const val = match[0]
    let type = 'plain'

    if (val.startsWith('#[')) {
      type = 'attr'
    } else if (
      val.startsWith('//') ||
      val.startsWith('#') ||
      val.startsWith('--') ||
      val.startsWith('/*')
    ) {
      type = 'comment'
    } else if (
      val.startsWith('"') ||
      val.startsWith("'") ||
      val.startsWith('`')
    ) {
      type = 'string'
    } else if (/^\d/.test(val)) {
      type = 'number'
    } else if (KEYWORDS.has(val)) {
      type = 'keyword'
    } else if (/^[A-Z][A-Za-z0-9_]*$/.test(val) && val.length > 1) {
      type = 'type'
    }

    tokens.push({ type, value: val })
    lastIndex = TOKEN_REGEX.lastIndex
  }

  if (lastIndex < code.length) {
    tokens.push({ type: 'plain', value: code.slice(lastIndex) })
  }

  return tokens
}

const TOKEN_CLASSES = {
  plain: 'text-[#eceae4]',
  comment: 'text-[#84998d] italic',
  string: 'text-[#e5c07b]',
  keyword: 'text-[#d4a5e8]',
  type: 'text-[#7ec8b8]',
  number: 'text-[#e49d76]',
  attr: 'text-[#d8c78a]',
}

export default function CodeBlock({ language = '', code = '' }) {
  const [copied, setCopied] = useState(false)
  const [wrapped, setWrapped] = useState(false)

  const normalizedLang = language.trim().toLowerCase()
  const langLabel = LANG_LABELS[normalizedLang] || (normalizedLang ? normalizedLang.toUpperCase() : 'Kod')

  const tokens = useMemo(() => highlightCode(code), [code])

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      // Clipboard izni yoksa sessizce geç
    }
  }

  return (
    <div className="my-3.5 rounded-xl overflow-hidden border border-[#343835] bg-[#1e211f] shadow-[0_4px_18px_rgba(30,28,24,0.08)]">
      {/* Üst başlık çubuğu */}
      <div className="flex items-center justify-between gap-2 px-3.5 py-2 bg-[#272b28] border-b border-[#343835]">
        <span className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#d6d3cb] select-none">
          <Code2 className="size-3.5 text-[#88b9a5]" />
          <span>{langLabel}</span>
        </span>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setWrapped((w) => !w)}
            title={wrapped ? 'Yatay kaydır' : 'Satırları kaydır'}
            aria-label={wrapped ? 'Yatay kaydır' : 'Satırları kaydır'}
            className={`p-1.5 rounded-md transition-colors cursor-pointer ${
              wrapped
                ? 'bg-[#363d39] text-[#eceae4]'
                : 'text-[#a4a9a5] hover:text-[#eceae4] hover:bg-[#323734]'
            }`}
          >
            <WrapText className="size-3.5" />
          </button>

          <button
            type="button"
            onClick={handleCopy}
            title="Kodu kopyala"
            aria-label="Kodu kopyala"
            className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11.5px] text-[#a4a9a5] hover:text-[#eceae4] hover:bg-[#323734] transition-colors cursor-pointer"
          >
            {copied ? (
              <>
                <Check className="size-3.5 text-[#88b9a5]" />
                <span className="text-[#88b9a5]">Kopyalandı</span>
              </>
            ) : (
              <Copy className="size-3.5" />
            )}
          </button>
        </div>
      </div>

      {/* Kod içeriği */}
      <pre
        className={`px-4 py-3.5 text-[13px] leading-[1.65] font-mono ${
          wrapped ? 'whitespace-pre-wrap break-words' : 'overflow-x-auto whitespace-pre'
        }`}
      >
        <code>
          {tokens.map((tok, i) => (
            <span key={i} className={TOKEN_CLASSES[tok.type]}>
              {tok.value}
            </span>
          ))}
        </code>
      </pre>
    </div>
  )
}
