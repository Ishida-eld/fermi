const fs = require('fs');
const parser = require('@babel/parser');

const code = fs.readFileSync('src/App.jsx', 'utf8');

try {
    parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });
    console.log('Syntax is valid!');
} catch (e) {
    console.log('Syntax Error found:');
    console.log(e.message);
    console.log('Location:', e.loc);
    // Show context
    const lines = code.split('\n');
    const start = Math.max(0, e.loc.line - 3);
    const end = Math.min(lines.length, e.loc.line + 2);
    console.log('Context:');
    console.log(lines.slice(start, end).join('\n'));
}
