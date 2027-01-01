// For your own checks in JavaScript: import { run } from './kit.mjs', then
//
//     run( { 'name': [ kind, function ] } );
//
// kind: number, integer, decimal, exact, date, phone, postcode or text. Async functions work too.
import { readFileSync, writeFileSync } from 'node:fs';

const KINDS = [ 'number', 'integer', 'decimal', 'exact', 'date', 'phone', 'postcode', 'text' ];

export async function run( checks ) {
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

			const got = await answer( check, item.input, extra );
			const control = await answer( check, item.control, extra );

			results.push( {
				name,
				id: item.id,
				got: got.value,
				crash: got.crash,
				control: control.value,
				error: control.error,
				garbage: ( await answer( check, 'abc', extra ) ).value,
			} );
		}
	}

	writeFileSync( output, JSON.stringify( results ) );
}

// The returned value as text, or null when the function refused the input. Also the error message, and again as crash
// if it usually means a mistake in the function, not a decision to refuse the input.
async function answer( check, text, extra ) {
	let value;

	try {
		value = await check( text, ...extra );
	} catch ( error ) {
		const message = String( error );
		const crashed = error instanceof TypeError || error instanceof ReferenceError;

		return { value: null, error: message, crash: crashed ? message : null };
	}

	if ( value === null || value === undefined || value === false || Number.isNaN( value ) ) {
		return { value: null };
	}

	// String() writes 2 ** 63 as 9223372036854776000. The number itself has all the digits.
	if ( Number.isInteger( value ) && ! Number.isSafeInteger( value ) ) {
		value = BigInt( value );
	}

	return { value: value instanceof Date ? day( value ) : String( value ) };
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
