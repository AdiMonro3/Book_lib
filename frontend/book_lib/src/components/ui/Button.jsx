import { Link } from 'react-router'

const variants = {
  primary: 'bg-forest text-paper hover:bg-forest/90',
  accent: 'bg-lime text-forest hover:bg-lime/80',
}

const base =
  'inline-flex h-12 cursor-pointer items-center justify-center whitespace-nowrap rounded-control px-10 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest'

const Button = ({ children, variant = 'primary', to, className = '', ...rest }) => {
  const classes = `${base} ${variants[variant]} ${className}`

  if (to) {
    return (
      <Link to={to} className={classes} {...rest}>
        {children}
      </Link>
    )
  }

  return (
    <button type="button" className={classes} {...rest}>
      {children}
    </button>
  )
}

export default Button
