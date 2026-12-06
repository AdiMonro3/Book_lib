import { Link } from 'react-router'

const variants = {
  primary: 'bg-forest text-paper hover:bg-forest/90',
  accent: 'bg-lime text-forest hover:bg-lime/80',
}

// "small" is for buttons inside lists, like Add on the "Add to a shelf" page.
const sizes = {
  normal: 'h-12 px-10 text-sm',
  small: 'h-9 px-5 text-xs',
}

const base =
  'inline-flex cursor-pointer items-center justify-center whitespace-nowrap rounded-control font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest'

const Button = ({ children, variant = 'primary', size = 'normal', to, className = '', ...rest }) => {
  const classes = `${base} ${sizes[size]} ${variants[variant]} ${className}`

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
