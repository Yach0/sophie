import { cn } from '@/lib/utils'

export const editorContainerClassName = (className?: string): string =>
  cn(
    'relative overflow-hidden rounded-xl border bg-background',
    // 'focus-within:border-black focus-within:ring-2 focus-within:ring-black/20',
    className,
  )

export const editorContentClassName = (editorClassName?: string): string =>
  cn(
    'prose prose-sm dark:prose-invert max-w-none',
    'min-h-37.5 w-full px-3 py-2',
    'focus:outline-none',
    // Blockquote styling
    '[&_blockquote]:border-l-4 [&_blockquote]:border-primary/50 [&_blockquote]:pl-4 [&_blockquote]:py-2 [&_blockquote]:my-2 [&_blockquote]:bg-muted/50 [&_blockquote]:rounded-r-md [&_blockquote]:italic [&_blockquote]:text-muted-foreground',
    // Collapsible blockquote indicator
    '[&_blockquote[data-collapsible="true"]]:border-l-primary [&_blockquote[data-collapsible="true"]]:border-dashed',
    // Code block styling
    '[&_pre]:bg-muted [&_pre]:rounded-md [&_pre]:p-3 [&_pre]:my-2 [&_pre]:overflow-x-auto [&_pre]:text-sm [&_pre]:font-mono',
    '[&_pre_code]:bg-transparent [&_pre_code]:p-0 [&_pre_code]:text-foreground',
    // Inline code styling
    '[&_code]:bg-muted [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_code]:text-sm [&_code]:font-mono [&_code]:text-foreground',
    // Spoiler styling in editor
    '[&_tg-spoiler]:bg-foreground/10 [&_tg-spoiler]:rounded [&_tg-spoiler]:px-0.5 [&_tg-spoiler]:outline-1 [&_tg-spoiler]:outline-dashed [&_tg-spoiler]:outline-foreground/30 [&_tg-spoiler]:cursor-text',
    '[&_tg-spoiler.ProseMirror-selectednode]:bg-foreground/20 [&_tg-spoiler.ProseMirror-selectednode]:outline-primary/50',
    '[&_tg-emoji]:inline-flex [&_tg-emoji]:items-center [&_tg-emoji]:justify-center [&_tg-emoji]:rounded [&_tg-emoji]:px-0.5 [&_tg-emoji]:outline-1 [&_tg-emoji]:outline-dashed [&_tg-emoji]:outline-foreground/20',
    editorClassName,
  )
