import { ComponentPreview, Previews } from '@react-buddy/ide-toolbox'
import { PaletteTree } from './palette'
import { ChatBubble } from '@/components/chat-bubble'

const ComponentPreviews = () => {
  return (
    <Previews palette={<PaletteTree />}>
      <ComponentPreview path="/ChatBubble">
        <ChatBubble />
      </ComponentPreview>
    </Previews>
  )
}

export default ComponentPreviews
