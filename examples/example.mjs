import { run } from '../kit.mjs';

run( {
	'Number()': [ 'number', ( text ) => Number( text ) ],
	'parseFloat()': [ 'number', ( text ) => parseFloat( text ) ],
	'new Date()': [ 'date', ( text ) => new Date( text ) ],
	'trim()': [ 'text', ( text ) => text.trim() ],
} );
