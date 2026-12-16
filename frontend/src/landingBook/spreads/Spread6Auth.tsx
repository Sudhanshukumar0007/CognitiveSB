import { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { supabase } from '../../lib/supabase';
import { toast } from 'sonner';

export default function Spread6Auth() {
  const [signup, setSignup] = useState({ name:'', email:'', password:'' });
  const [login, setLogin] = useState({ email:'', password:'' });
  const [loading, setLoading] = useState(false);
  const googleAuthEnabled = import.meta.env.VITE_ENABLE_GOOGLE_AUTH === 'true';
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || '/dashboard';

  const handleSignup = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data, error } = await supabase.auth.signUp({
        email: signup.email,
        password: signup.password,
        options: {
          data: {
            full_name: signup.name,
          }
        }
      });

      if (error) throw error;

      // FE-07: with email confirmation enabled Supabase returns no session yet.
      if (data.session) {
        toast.success('Account created!');
        navigate(redirectTo, { replace: true });
      } else {
        toast.success('Account created! Check your email to confirm your address, then log in.');
      }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Error signing up');
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { error } = await supabase.auth.signInWithPassword({
        email: login.email,
        password: login.password,
      });

      if (error) throw error;

      toast.success('Welcome back!');
      navigate(redirectTo, { replace: true });
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Error logging in');
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleAuth = async () => {
    setLoading(true);
    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: { redirectTo: `${window.location.origin}/dashboard` },
      });
      if (error) throw error;
    } catch (error) {
      const message = error instanceof Error && error.message === 'Unsupported provider: provider is not enabled'
        ? 'Google sign-in is not enabled for this Supabase project. Use email/password or enable Google in Supabase.'
        : error instanceof Error ? error.message : 'Google sign-in failed';
      toast.error(message);
      setLoading(false);
    }
  };

  const handleForgotPassword = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (!login.email) {
      toast.error('Enter your email first');
      return;
    }
    setLoading(true);
    try {
      const { error } = await supabase.auth.resetPasswordForEmail(login.email, {
        redirectTo: `${window.location.origin}/reset-password`,
      });
      if (error) throw error;
      toast.success('Password reset email sent');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Could not send reset email');
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {/* LEFT PAGE — Sign Up */}
      <div className="page left" id="signup">
        <div className="page-content">
          <h2 style={{ marginBottom: 4 }}>New Page</h2>
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.8rem', opacity:0.45, marginBottom:20 }}>
            Start your learning journey ✏️
          </p>
          <form onSubmit={handleSignup}>
            <label className="form-label">Your name</label>
            <input className="form-input" type="text" placeholder="Ada Lovelace"
              value={signup.name} onChange={e=>setSignup({...signup,name:e.target.value})} required disabled={loading} />

            <label className="form-label">Email</label>
            <input className="form-input" type="email" placeholder="ada@shadowbyte.ai"
              value={signup.email} onChange={e=>setSignup({...signup,email:e.target.value})} required disabled={loading} />

            <label className="form-label">Password</label>
            <input className="form-input" type="password" placeholder="••••••••"
              value={signup.password} onChange={e=>setSignup({...signup,password:e.target.value})} required disabled={loading} />


            <button type="submit" disabled={loading} className="btn-primary" style={{ width:'100%', marginBottom:10, textAlign:'center' }}>
              {loading ? 'Processing...' : 'Create Account'}
            </button>
            <a href="/privacy" style={{ color: 'var(--purple)' }}>Privacy and data use</a>
          </form>
          {googleAuthEnabled && (
            <button type="button" className="google-stamp" disabled={loading} onClick={handleGoogleAuth}>
              🔖 Continue with Google
            </button>
          )}
        </div>
      </div>

      {/* RIGHT PAGE — Login */}
      <div className="page right" id="login">
        <div className="page-content">
          <h2 style={{ marginBottom: 4 }}>Already have notes?</h2>
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.8rem', opacity:0.45, marginBottom:20 }}>
            Pick up right where you left off 📖
          </p>
          <form onSubmit={handleLogin}>
            <label className="form-label">Email</label>
            <input className="form-input" type="email" placeholder="ada@shadowbyte.ai"
              value={login.email} onChange={e=>setLogin({...login,email:e.target.value})} required disabled={loading} />

            <label className="form-label">Password</label>
            <input className="form-input" type="password" placeholder="••••••••"
              value={login.password} onChange={e=>setLogin({...login,password:e.target.value})} required disabled={loading} />

            <button type="submit" disabled={loading} className="btn-primary" style={{ width:'100%', marginBottom:10, textAlign:'center' }}>
              {loading ? 'Processing...' : 'Continue →'}
            </button>
          </form>
          {googleAuthEnabled && (
            <button type="button" className="google-stamp" style={{ marginBottom:12 }} disabled={loading} onClick={handleGoogleAuth}>
              🔖 Sign in with Google
            </button>
          )}
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.8rem', textAlign:'center' }}>
            <button type="button" onClick={handleForgotPassword} disabled={loading} style={{ background:'none', border:'none', cursor:'pointer', color:'var(--purple)', fontFamily:'inherit', fontSize:'inherit', borderBottom:'1px dashed var(--purple)' }}>
              Forgot password?
            </button>
          </p>
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.7rem', opacity:0.35, marginTop:'auto', position:'absolute', bottom:28, left:20, right:20, textAlign:'center' }}>
            ShadowByte AI can make mistakes. Always verify critical information.
          </p>
        </div>
      </div>
    </>
  );
}
