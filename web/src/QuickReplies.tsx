/**
 * The quick replies: buttons under Sazi's last message that the candidate can press instead of
 * typing. Their texts come from the server, already in the conversation's language. Nothing when
 * there are none.
 */
export default function QuickReplies({
  replies,
  onPress,
}: {
  replies: string[]
  onPress: (text: string) => void
}) {
  if (replies.length === 0) return null
  return (
    <div className="quick-replies" role="group" aria-label="Quick replies">
      {replies.map((text) => (
        <button key={text} type="button" className="quick-reply" onClick={() => onPress(text)}>
          {text}
        </button>
      ))}
    </div>
  )
}
