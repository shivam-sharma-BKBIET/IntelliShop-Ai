import React, { useId } from 'react';

export function BrandLogo({ size = 32 }: { size?: number }) {
  const uid = useId().replace(/:/g, '');
  const gradId = `ishop-grad-${size}-${uid}`;
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      style={{
        display: 'block',
        flexShrink: 0,
        filter: 'drop-shadow(0 4px 12px rgba(99, 102, 241, 0.35))',
      }}
    >
      <defs>
        <linearGradient id={gradId} x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#4f46e5" />
          <stop offset="55%" stopColor="#7c3aed" />
          <stop offset="100%" stopColor="#06b6d4" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="36" height="36" rx="11" fill={`url(#${gradId})`} />
      <rect x="2.5" y="2.5" width="35" height="35" rx="10.5" stroke="rgba(255,255,255,0.22)" />
      {/* Modern shopping bag handle */}
      <path
        d="M15.2 15.5V13.4C15.2 10.97 17.35 9 20 9C22.65 9 24.8 10.97 24.8 13.4V15.5"
        stroke="white"
        strokeWidth="2.1"
        strokeLinecap="round"
      />
      {/* Sleek tapered shopping bag body */}
      <path
        d="M11.6 15.5H28.4L29.6 28.4C29.75 29.8 28.65 31 27.25 31H12.75C11.35 31 10.25 29.8 10.4 28.4L11.6 15.5Z"
        fill="rgba(255,255,255,0.14)"
        stroke="white"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      {/* AI intelligence 4-point spark inside bag */}
      <path
        d="M20 18.6L21.15 21.85L24.4 23L21.15 24.15L20 27.4L18.85 24.15L15.6 23L18.85 21.85L20 18.6Z"
        fill="#ffffff"
      />
    </svg>
  );
}
