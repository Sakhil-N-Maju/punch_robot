/** A name is only spoken for a consented, recognised visitor. */
export function greetingSentence(greeting) {
  const name = greeting?.status === 'known' && greeting.name;
  return name
    ? `Hello, ${name}! Good to see you again. How can I help you?`
    : 'Hello! Welcome to Adi Shankara. How can I help you today?';
}
