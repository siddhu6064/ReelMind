import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, CheckCircle, Zap } from 'lucide-react'
import { track } from '@/lib/analytics'

const FEATURES = [
  { emoji: '⚡', title: 'Under 60 seconds', desc: 'From URL to structured note faster than you can watch an intro.' },
  { emoji: '🎯', title: 'Timestamp deep-links', desc: 'Every key point links back to the exact moment in the video.' },
  { emoji: '🔍', title: 'Semantic search', desc: 'Find any note by concept, not just by title.' },
  { emoji: '🤖', title: 'AI chat', desc: 'Ask questions about a note or your entire library.' },
  { emoji: '📤', title: 'Export anywhere', desc: 'Markdown, PDF, or push directly to Notion.' },
  { emoji: '📱', title: 'Native mobile', desc: 'Share from any app — YouTube, TikTok, Instagram — directly to ReelMind.' },
]

const PLATFORMS = ['YouTube', 'Instagram', 'TikTok', 'Twitter / X', 'Facebook']

export default function LandingPage() {
  useEffect(() => {
    document.title = 'ReelMind — Turn any video into structured notes'
  }, [])

  return (
    <div style={{ fontFamily: 'DM Sans, system-ui, sans-serif', minHeight: '100vh', background: '#f8fafc' }}>

      {/* Nav */}
      <nav style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '18px 32px', background: '#fff', borderBottom: '1px solid #f1f5f9' }}>
        <span style={{ fontFamily: 'Syne, system-ui', fontWeight: 800, fontSize: '20px', color: '#0f172a', letterSpacing: '-0.5px' }}>
          Reel<span style={{ color: '#4538d1' }}>Mind</span>
        </span>
        <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
          <Link to="/import" style={{ fontSize: '14px', color: '#64748b', textDecoration: 'none' }}>Sign in</Link>
          <Link
            to="/import"
            onClick={() => track.upgradeClicked('import')}
            style={{ fontSize: '14px', fontWeight: 600, color: '#fff', background: '#4538d1', padding: '8px 18px', borderRadius: '10px', textDecoration: 'none' }}
          >
            Get started free
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section style={{ maxWidth: '800px', margin: '0 auto', padding: '80px 32px 60px', textAlign: 'center' }}>
        <div style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', background: '#eef2ff', color: '#4538d1', borderRadius: '100px', padding: '6px 16px', fontSize: '13px', fontWeight: 600, marginBottom: '24px' }}>
          <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#4538d1', display: 'inline-block' }} />
          Now available on iOS &amp; Android
        </div>
        <h1 style={{ fontFamily: 'Syne, system-ui', fontWeight: 800, fontSize: 'clamp(36px, 6vw, 60px)', lineHeight: 1.05, letterSpacing: '-0.04em', color: '#0f172a', marginBottom: '20px' }}>
          Turn any video into<br />
          <span style={{ color: '#4538d1' }}>structured knowledge</span>
        </h1>
        <p style={{ fontSize: '18px', color: '#475569', lineHeight: 1.7, maxWidth: '540px', margin: '0 auto 36px' }}>
          Share any YouTube, Instagram, TikTok, Twitter, or Facebook video.
          Get a TL;DR, key points with timestamps, action items, and AI chat — in under 60 seconds.
        </p>
        <div style={{ display: 'flex', gap: '12px', justifyContent: 'center', flexWrap: 'wrap' }}>
          <Link
            to="/import"
            style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', background: '#4538d1', color: '#fff', padding: '14px 28px', borderRadius: '14px', fontWeight: 700, fontSize: '15px', textDecoration: 'none', fontFamily: 'Syne, system-ui' }}
          >
            Start for free <ArrowRight size={16} />
          </Link>
          <a
            href="https://apps.apple.com/app/reelmind"
            style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', background: '#0f172a', color: '#fff', padding: '14px 28px', borderRadius: '14px', fontWeight: 600, fontSize: '15px', textDecoration: 'none' }}
          >
            App Store
          </a>
          <a
            href="https://play.google.com/store/apps/details?id=app.reelmind.android"
            style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', background: '#0f172a', color: '#fff', padding: '14px 28px', borderRadius: '14px', fontWeight: 600, fontSize: '15px', textDecoration: 'none' }}
          >
            Google Play
          </a>
        </div>
        <p style={{ fontSize: '13px', color: '#94a3b8', marginTop: '16px' }}>
          Free: 10 notes/month · No credit card required
        </p>
      </section>

      {/* Platforms */}
      <section style={{ textAlign: 'center', padding: '0 32px 60px' }}>
        <p style={{ fontSize: '13px', color: '#94a3b8', marginBottom: '12px' }}>Works with</p>
        <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', flexWrap: 'wrap' }}>
          {PLATFORMS.map(p => (
            <span key={p} style={{ background: '#fff', border: '1px solid #e2e8f0', color: '#475569', padding: '7px 16px', borderRadius: '100px', fontSize: '13px', fontWeight: 500 }}>
              {p}
            </span>
          ))}
        </div>
      </section>

      {/* Features */}
      <section style={{ maxWidth: '900px', margin: '0 auto', padding: '0 32px 80px' }}>
        <h2 style={{ fontFamily: 'Syne, system-ui', fontWeight: 800, fontSize: '32px', textAlign: 'center', color: '#0f172a', marginBottom: '40px', letterSpacing: '-0.02em' }}>
          Everything you need to actually use what you save
        </h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
          {FEATURES.map(f => (
            <div key={f.title} style={{ background: '#fff', border: '1px solid #f1f5f9', borderRadius: '20px', padding: '24px' }}>
              <div style={{ fontSize: '28px', marginBottom: '12px' }}>{f.emoji}</div>
              <h3 style={{ fontFamily: 'Syne, system-ui', fontWeight: 700, fontSize: '16px', color: '#0f172a', marginBottom: '6px' }}>{f.title}</h3>
              <p style={{ fontSize: '14px', color: '#64748b', lineHeight: 1.6 }}>{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Pricing */}
      <section style={{ maxWidth: '700px', margin: '0 auto', padding: '0 32px 80px' }}>
        <h2 style={{ fontFamily: 'Syne, system-ui', fontWeight: 800, fontSize: '32px', textAlign: 'center', color: '#0f172a', marginBottom: '32px', letterSpacing: '-0.02em' }}>
          Simple pricing
        </h2>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
          {[
            { name: 'Free', price: '$0', period: 'forever', features: ['10 notes / month', '3 collections', 'Per-note AI chat', 'Markdown export'], cta: 'Get started', highlight: false },
            { name: 'Pro', price: '$9.99', period: '/month', features: ['Unlimited notes', 'Unlimited collections', 'Library-wide AI chat', 'Notion export', 'Priority processing'], cta: 'Upgrade to Pro', highlight: true },
          ].map(plan => (
            <div key={plan.name} style={{ background: plan.highlight ? '#4538d1' : '#fff', border: plan.highlight ? 'none' : '1px solid #e2e8f0', borderRadius: '20px', padding: '28px' }}>
              <p style={{ fontFamily: 'Syne', fontWeight: 800, fontSize: '20px', color: plan.highlight ? '#fff' : '#0f172a', marginBottom: '4px' }}>{plan.name}</p>
              <p style={{ color: plan.highlight ? 'rgba(255,255,255,0.8)' : '#64748b', fontSize: '14px', marginBottom: '20px' }}>
                <strong style={{ fontSize: '28px', fontFamily: 'Syne', color: plan.highlight ? '#a8f7d4' : '#0f172a' }}>{plan.price}</strong>
                {plan.period}
              </p>
              <ul style={{ listStyle: 'none', marginBottom: '24px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {plan.features.map(f => (
                  <li key={f} style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '14px', color: plan.highlight ? 'rgba(255,255,255,0.9)' : '#475569' }}>
                    <CheckCircle size={14} color={plan.highlight ? '#a8f7d4' : '#4538d1'} />
                    {f}
                  </li>
                ))}
              </ul>
              <Link
                to="/import"
                style={{ display: 'block', textAlign: 'center', padding: '12px', borderRadius: '12px', background: plan.highlight ? '#a8f7d4' : '#4538d1', color: plan.highlight ? '#0a2e20' : '#fff', fontWeight: 700, fontSize: '14px', textDecoration: 'none', fontFamily: 'Syne' }}
              >
                {plan.cta}
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer style={{ borderTop: '1px solid #e2e8f0', padding: '24px 32px', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px', background: '#fff' }}>
        <span style={{ fontFamily: 'Syne', fontWeight: 800, color: '#0f172a' }}>Reel<span style={{ color: '#4538d1' }}>Mind</span></span>
        <div style={{ display: 'flex', gap: '20px', fontSize: '13px', color: '#94a3b8' }}>
          <a href="https://reelmind.app/privacy" style={{ color: '#94a3b8', textDecoration: 'none' }}>Privacy</a>
          <a href="https://reelmind.app/terms" style={{ color: '#94a3b8', textDecoration: 'none' }}>Terms</a>
          <a href="mailto:support@reelmind.app" style={{ color: '#94a3b8', textDecoration: 'none' }}>Support</a>
        </div>
      </footer>
    </div>
  )
}
