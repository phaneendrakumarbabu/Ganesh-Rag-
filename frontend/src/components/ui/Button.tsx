import React from 'react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'outline';
  size?: 'sm' | 'md' | 'lg';
}

export const Button: React.FC<ButtonProps> = ({
  className,
  variant = 'secondary',
  size = 'md',
  children,
  ...props
}) => {
  const base = "inline-flex items-center justify-center font-medium transition-colors duration-150 rounded-md focus-visible:outline-none disabled:opacity-50 disabled:pointer-events-none";
  
  const variants = {
    primary: "bg-accent-code text-bg hover:opacity-90 font-semibold",
    secondary: "bg-surface hover:bg-raised text-text-main border border-border",
    outline: "border border-border hover:bg-surface text-text-main",
    ghost: "hover:bg-raised text-text-muted hover:text-text-main",
  };

  const sizes = {
    sm: "h-8 px-2.5 text-xs gap-1.5",
    md: "h-9 px-3 text-sm gap-2",
    lg: "h-10 px-4 text-base gap-2.5",
  };

  return (
    <button
      className={twMerge(clsx(base, variants[variant], sizes[size], className))}
      {...props}
    >
      {children}
    </button>
  );
};
