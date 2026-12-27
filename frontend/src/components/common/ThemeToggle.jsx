import { Moon, Sun } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import { useAuth } from '../../context/AuthContext';

export function ThemeToggle() {
  const { resolved, toggleTheme } = useTheme();
  const { isAuthenticated, updateProfile } = useAuth();

  const handleToggle = () => {
    const next = resolved === 'dark' ? 'light' : 'dark';
    toggleTheme();
    if (isAuthenticated) {
      updateProfile({ theme_preference: next }).catch(() => {
        // Keep local theme even if background profile sync fails
      });
    }
  };

  return (
    <button
      type="button"
      className="icon-btn"
      onClick={handleToggle}
      aria-label={`Switch to ${resolved === 'dark' ? 'light' : 'dark'} mode`}
      title={`Switch to ${resolved === 'dark' ? 'light' : 'dark'} mode`}
    >
      {resolved === 'dark' ? <Sun size={17} aria-hidden="true" /> : <Moon size={17} aria-hidden="true" />}
    </button>
  );
}
