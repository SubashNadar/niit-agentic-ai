// Sample JavaScript file — use with action=explain or debug

function greet(name) {
  if (!name) {
    return "Hello, stranger";
  }
  return `Hello, ${name}`;
}

function greetAll(names) {
  return names.map(greet);
}

console.log(greetAll(["Ada", "Grace", ""]));
