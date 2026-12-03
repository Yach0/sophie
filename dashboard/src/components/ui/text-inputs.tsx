import { IconPlus, IconTrash } from '@tabler/icons-react'
import { Button } from './button'
import { Input } from './input'
import { cn } from '@/lib/utils'

interface TextInputsProps {
  values: Array<string>
  onChange: (values: Array<string>) => void
  placeholder?: string
  className?: string
}

export function TextInputs({
  values,
  onChange,
  placeholder,
  className,
}: TextInputsProps) {
  const effectiveValues = values.length === 0 ? [''] : values

  const handleAdd = () => {
    const currentValues = values.length === 0 ? [''] : values
    const newValues = [...currentValues]
    newValues.splice(1, 0, '')
    onChange(newValues)
  }

  const handleChange = (index: number, value: string) => {
    const newValues = [...values]
    newValues[index] = value
    onChange(newValues)
  }

  const handleRemove = (index: number) => {
    const newValues = values.filter((_, i) => i !== index)
    onChange(newValues)
  }

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      {effectiveValues.map((value, index) => (
        <div key={`${value}-${values.length}`} className="flex gap-2">
          <Input
            value={value}
            onChange={(e) => handleChange(index, e.target.value)}
            placeholder={placeholder}
            className="rounded-xl"
          />
          {index === 0 ? (
            <Button
              type="button"
              variant="outline"
              size="icon"
              onClick={handleAdd}
              className="h-9 w-9 rounded-xl shrink-0"
            >
              <IconPlus size={18} />
            </Button>
          ) : (
            <Button
              type="button"
              variant="outline"
              size="icon"
              onClick={() => handleRemove(index)}
              className="h-9 w-9 rounded-xl shrink-0 text-destructive hover:text-destructive"
            >
              <IconTrash size={18} />
            </Button>
          )}
        </div>
      ))}
    </div>
  )
}
