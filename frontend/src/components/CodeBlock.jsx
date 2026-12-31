import { useState } from 'react'
import { Highlight, Prism } from 'prism-react-renderer'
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
  xml: 'XML',
  css: 'CSS',
  c: 'C',
  cpp: 'C++',
  'c++': 'C++',
  cs: 'C#',
  csharp: 'C#',
  java: 'Java',
  go: 'Go',
  kotlin: 'Kotlin',
  kt: 'Kotlin',
  swift: 'Swift',
  graphql: 'GraphQL',
  md: 'Markdown',
  markdown: 'Markdown',
  text: 'Metin',
  plaintext: 'Metin',
}

const LANG_ALIASES = {
  rs: 'rust',
  'c++': 'cpp',
  cs: 'clike',
  csharp: 'clike',
  java: 'clike',
  sh: 'clike',
  bash: 'clike',
  shell: 'clike',
  ps1: 'clike',
  powershell: 'clike',
}

// Konsept A'ya özel sıcak koyu mürekkep Prism teması
const DOCRAG_DARK_THEME = {
  plain: {
    color: '#eceae4',
    backgroundColor: '#1e211f',
  },
  styles: [
    {
      types: ['comment', 'prolog', 'doctype', 'cdata'],
      style: { color: '#84998d', fontStyle: 'italic' },
    },
    {
      types: ['punctuation', 'operator'],
      style: { color: '#b4bcb7' },
    },
    {
      types: ['string', 'attr-value', 'char', 'regex', 'template-string'],
      style: { color: '#e5c07b' },
    },
    {
      types: ['keyword', 'atrule', 'selector', 'important'],
      style: { color: '#d4a5e8' },
    },
    {
      types: ['function', 'function-variable', 'method'],
      style: { color: '#9cc4e8' },
    },
    {
      types: ['class-name', 'builtin', 'maybe-class-name', 'namespace', 'tag'],
      style: { color: '#7ec8b8' },
    },
    {
      types: ['number', 'boolean', 'constant', 'symbol'],
      style: { color: '#e49d76' },
    },
    {
      types: ['attr-name', 'property', 'variable', 'parameter'],
      style: { color: '#d8c78a' },
    },
    {
      types: ['deleted'],
      style: { color: '#e08b8b' },
    },
    {
      types: ['inserted'],
      style: { color: '#88b9a5' },
    },
  ],
}

function resolvePrismLanguage(normalizedLang) {
  if (!normalizedLang) return 'plain'
  const mapped = LANG_ALIASES[normalizedLang] || normalizedLang
  return Prism.languages[mapped] ? mapped : 'plain'
}

export default function CodeBlock({ language = '', code = '' }) {
  const [copied, setCopied] = useState(false)
  const [wrapped, setWrapped] = useState(false)

  const normalizedLang = language.trim().toLowerCase()
  const langLabel =
    LANG_LABELS[normalizedLang] ||
    (normalizedLang ? normalizedLang.toUpperCase() : 'Kod')
  const prismLang = resolvePrismLanguage(normalizedLang)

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

      {/* Kod içeriği (prism-react-renderer) */}
      <Highlight
        prism={Prism}
        theme={DOCRAG_DARK_THEME}
        code={code}
        language={prismLang}
      >
        {({ tokens, getLineProps, getTokenProps }) => (
          <pre
            className={`px-4 py-3.5 text-[13px] leading-[1.65] font-mono bg-[#1e211f] text-[#eceae4] ${
              wrapped
                ? 'whitespace-pre-wrap break-words'
                : 'overflow-x-auto whitespace-pre'
            }`}
          >
            <code>
              {tokens.map((line, lineIndex) => {
                const lineProps = getLineProps({ line })
                return (
                  <div key={lineIndex} {...lineProps}>
                    {line.map((token, tokenIndex) => {
                      const tokenProps = getTokenProps({ token })
                      return <span key={tokenIndex} {...tokenProps} />
                    })}
                  </div>
                )
              })}
            </code>
          </pre>
        )}
      </Highlight>
    </div>
  )
}
