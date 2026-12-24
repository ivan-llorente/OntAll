/** How long somebody still has to sign, said to a person */
export const left = (seconds: number) => seconds <= 0 ? "Its time has passed" : seconds < 60 ? "Less than a minute" : `${Math.ceil(seconds / 60)} minute${Math.ceil(seconds / 60) === 1 ? "" : "s"}`;
