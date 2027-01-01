// For your own checks in JavaScript: import { run } from './kit.mjs', then
//
//     run( { 'name': [ kind, function ] } );
//
// kind: number, integer, decimal, date, phone, postcode or text.
import { readFileSync, writeFileSync } from 'node:fs';

const KINDS = [ 'number', 'integer', 'decimal', 'date', 'phone', 'postcode', 'text' ];

export function run( checks ) {
	const [ , , input, output ] = process.argv;
	const cases = JSON.parse( readFileSync( input, 'utf8' ) );
	const results = [];

	for ( const [ name, [ kind, check ] ] of Object.entries( checks ) ) {
		if ( ! KINDS.includes( kind ) ) {
			throw new Error( `${ name }: unknown kind "${ kind }". Use one of: ${ KINDS.join( ', ' ) }.` );
		}

		const types = kind === 'number' ? [ 'integer', 'decimal' ] : [ kind ];

		for ( const item of cases.filter( ( { type } ) => types.includes( type ) ) ) {
			const extra = item.country ? [ item.country ] : [];

			results.push( {
				name,
				id: item.id,
				got: answer( check, item.input, extra ),
				control: answer( check, item.control, extra ),
				garbage: answer( check, 'abc', extra ),
			} );
		}
	}

	writeFileSync( output, JSON.stringify( results ) );
}

// The returned value as text, or null when the function refused the input.
function answer( check, text, extra ) {
	let value;

	try {
		value = check( text, ...extra );
	} catch {
		return null;
	}

	if ( value === null || value === undefined || value === false || Number.isNaN( value ) ) {
		return null;
	}

	return value instanceof Date ? day( value ) : String( value );
}

// new Date( '2026-12-29' ) is midnight in UTC, new Date( '29 December 2026' ) is midnight here.
function day( date ) {
	if ( Number.isNaN( date.getTime() ) ) {
		return null;
	}

	if ( date.getUTCHours() === 0 && date.getUTCMinutes() === 0 ) {
		return date.toISOString().slice( 0, 10 );
	}

	const two = ( number ) => String( number ).padStart( 2, '0' );

	return `${ date.getFullYear() }-${ two( date.getMonth() + 1 ) }-${ two( date.getDate() ) }`;
}
